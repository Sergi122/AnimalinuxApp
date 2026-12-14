-- ════════════════════════════════════════════════════════════════════════
-- AnimaLinux community · endurecimiento antes de la campaña (14-dic-2026)
-- APLICADO el 14-dic-2026 en animalinux-community (migración hardening_campana_2026_12).
--
-- Qué arregla:
--   1. Votos: un voto por pack y por conexión (IP con hash), aunque se inventen
--      muchos "voter" distintos.
--   2. Descargas: cuentan una vez por pack, por IP y por día.
--   3. Nadie puede tocar pack_votes / pack_downloads directamente (solo vía las
--      funciones); se quitan permisos que la API no necesita (TRUNCATE, etc.).
--   4. Packs: solo se ven los verificados (o los propios); límites de nombre,
--      tags, poses y rutas; máximo de subidas por IP y por hora.
--   5. Storage: solo nombres con el formato que generan la web y la app
--      (carpeta aleatoria/marca de tiempo.ext); límite del bucket packs a 20 MB.
--
-- La IP nunca se guarda tal cual: sha256(ip + sal secreta). La sal vive en una
-- tabla privada (fuera del esquema público) y no sale por la API.
-- ════════════════════════════════════════════════════════════════════════

begin;

-- ── 0. Utilidades privadas ─────────────────────────────────────────────────
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create table if not exists private.settings (k text primary key, v text not null);
insert into private.settings (k, v)
  values ('ip_salt', encode(extensions.gen_random_bytes(32), 'hex'))
  on conflict (k) do nothing;

-- hash de la IP de quien llama a la API (PostgREST deja las cabeceras en
-- request.headers). Sin cabecera de IP devuelve NULL y los límites por IP no se
-- aplican (mejor eso que juntar a todo el mundo en una sola "IP").
create or replace function private.caller_hash() returns text
language sql stable security definer set search_path = '' as $$
  select case when ip is null or ip = '' then null else
         encode(extensions.digest(ip || (select v from private.settings where k = 'ip_salt'),
                'sha256'), 'hex') end
  from (select btrim(split_part(
          current_setting('request.headers', true)::json ->> 'x-forwarded-for', ',', 1)) ip) x;
$$;
revoke all on function private.caller_hash() from public, anon, authenticated;

-- ── 1. Votos: uno por pack y por IP ─────────────────────────────────────────
alter table public.pack_votes add column if not exists ip_hash text;
create unique index if not exists pack_votes_one_per_ip
  on public.pack_votes (pack_id, ip_hash) where ip_hash is not null;

create or replace function public.vote_pack(p_pack uuid, p_voter text, p_on boolean default true)
returns integer
language plpgsql security definer set search_path = '' as $$
declare n integer; h text := private.caller_hash();
begin
  if p_voter is null or char_length(p_voter) not between 16 and 64 then
    raise exception 'votante inválido';
  end if;
  if not exists (select 1 from public.packs where id = p_pack and verified) then
    raise exception 'pack inexistente';
  end if;
  if p_on then
    insert into public.pack_votes (pack_id, voter, ip_hash)
    values (p_pack, p_voter, h)
    on conflict do nothing;           -- mismo voter o misma IP: no suma
  else
    delete from public.pack_votes
     where pack_id = p_pack and (voter = p_voter or ip_hash = h);
  end if;
  select count(*) into n from public.pack_votes where pack_id = p_pack;
  update public.packs set votes = n where id = p_pack;
  return n;
end;
$$;

-- ── 2. Descargas: una por pack, por IP y por día ────────────────────────────
create table if not exists public.pack_downloads (
  pack_id uuid not null references public.packs(id) on delete cascade,
  ip_hash text not null,          -- sin IP conocida no se registra (ver la función)
  day     date not null default current_date,
  primary key (pack_id, ip_hash, day)
);
alter table public.pack_downloads enable row level security;   -- sin políticas: solo la función

create or replace function public.increment_pack_downloads(pack_id uuid)
returns void
language plpgsql security definer set search_path = '' as $$
declare p uuid := pack_id; h text := private.caller_hash();
begin
  if not exists (select 1 from public.packs where id = p and verified) then
    return;
  end if;
  if h is not null then
    insert into public.pack_downloads (pack_id, ip_hash) values (p, h)
    on conflict do nothing;
    if not found then
      return;                         -- esta IP ya la bajó hoy
    end if;
  end if;
  update public.packs set downloads = downloads + 1 where id = p;
end;
$$;
-- limpieza: las marcas viejas no hacen falta; se pueden borrar de vez en cuando
-- (opcional con pg_cron: delete from public.pack_downloads where day < current_date - 7)

-- ── 3. Permisos de tabla: solo lo que la API usa ─────────────────────────────
revoke all on public.pack_votes, public.pack_downloads from anon, authenticated;
revoke truncate, trigger, references on public.packs from anon, authenticated;
revoke update, delete on public.packs from anon;          -- anon nunca edita ni borra
grant execute on function public.vote_pack(uuid, text, boolean) to anon, authenticated;
grant execute on function public.increment_pack_downloads(uuid) to anon, authenticated;

-- ── 4. Packs: qué se ve y qué se puede subir ─────────────────────────────────
drop policy if exists packs_public_read on public.packs;
create policy packs_public_read on public.packs for select
  to anon, authenticated
  using (verified or (auth.uid() is not null and auth.uid() = user_id));

alter table public.packs add column if not exists creator_hash text;

-- Las validaciones van en el trigger de abajo (solo al SUBIR): así no afectan
-- a los 24 packs que ya existen cuando se les suma un voto o una descarga.

-- antispam: como mucho 5 packs por IP y hora, y 40 en total por hora
create or replace function private.packs_before_insert() returns trigger
language plpgsql security definer set search_path = '' as $$
declare h text := private.caller_hash();
begin
  new.creator_hash := h;
  new.verified := false; new.votes := 0; new.downloads := 0;
  new.name := btrim(new.name);
  if char_length(new.name) not between 1 and 60 then
    raise exception 'El nombre debe tener entre 1 y 60 letras.';
  end if;
  if new.file_path !~ '^[0-9a-f-]{32,36}/[0-9]{13}\.(alpack|gif|mp4)$'
     or (new.preview_path is not null
         and new.preview_path !~ '^[0-9a-f-]{32,36}/[0-9]{13}\.png$') then
    raise exception 'Ruta de archivo no válida.';
  end if;
  if new.file_size is not null and new.file_size not between 1 and 20971520 then
    raise exception 'El archivo debe pesar como mucho 20 MB.';
  end if;
  if new.tags is not null and (cardinality(new.tags) > 8
       or exists (select 1 from unnest(new.tags) t where char_length(t) > 24 or t ~ '[<>]')) then
    raise exception 'Como mucho 8 etiquetas de hasta 24 letras.';
  end if;
  if new.poses is not null and (cardinality(new.poses) > 20
       or exists (select 1 from unnest(new.poses) p where p !~ '^[a-z0-9_-]{1,32}$')) then
    raise exception 'Lista de poses no válida.';
  end if;
  if h is not null and (select count(*) from public.packs
       where creator_hash = h and created_at > now() - interval '1 hour') >= 5 then
    raise exception 'Demasiadas subidas seguidas. Prueba en una hora.';
  end if;
  if (select count(*) from public.packs where created_at > now() - interval '1 hour') >= 40 then
    raise exception 'El catálogo recibe muchas subidas ahora. Prueba en un rato.';
  end if;
  return new;
end;
$$;
drop trigger if exists packs_before_insert on public.packs;
create trigger packs_before_insert before insert on public.packs
  for each row execute function private.packs_before_insert();

-- ── 5. Storage: solo nombres con el formato de la app/web ───────────────────
drop policy if exists packs_storage_public_insert on storage.objects;
create policy packs_storage_public_insert on storage.objects for insert
  to anon, authenticated
  with check (
    (bucket_id = 'packs'    and name ~ '^[0-9a-f-]{32,36}/[0-9]{13}\.(alpack|gif|mp4)$')
 or (bucket_id = 'previews' and name ~ '^[0-9a-f-]{32,36}/[0-9]{13}\.png$')
  );
update storage.buckets set file_size_limit = 20971520 where id = 'packs';   -- 20 MB (hoy el mayor pesa 1,9 MB)

commit;
