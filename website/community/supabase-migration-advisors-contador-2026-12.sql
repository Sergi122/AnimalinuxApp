-- ════════════════════════════════════════════════════════════════════════
-- AnimaLinux community · avisos del linter + Contador (15-dic-2026)
-- Migración: advisors_rls_initplan_fk_index_contador_2026_12
--
--   1. Políticas RLS de packs/storage con (select auth.uid()): se evalúa una
--      vez por consulta y no por fila (aviso auth_rls_initplan). Mismo efecto.
--      packs_own_delete pasa de rol «public» a «authenticated» (anon ya no
--      tenía permiso DELETE; sin cambio práctico).
--   2. Índice para la clave foránea packs.user_id (aviso unindexed_foreign_keys).
--   3. Las RPC vote_pack / increment_pack_downloads: se quita EXECUTE a PUBLIC
--      y se deja explícito solo para anon/authenticated (la app y la web las usan).
--   4. Poses al subir: se aceptan mayúsculas como en la web y en la app
--      ([A-Za-z0-9_-]{1,32}); antes la web dejaba «Walk» y la base lo rechazaba.
--      Las poses del Contador (key, key_left, click, paw…) ya pasaban.
--      La columna kind no cambia: un Contador se sube como alpack (el tipo
--      «counter» va dentro de mascot.json, no en la tabla).
-- ════════════════════════════════════════════════════════════════════════

-- 1. RLS sin re-evaluar auth.uid() por fila
drop policy if exists packs_public_read on public.packs;
create policy packs_public_read on public.packs for select
  to anon, authenticated
  using (verified or ((select auth.uid()) is not null and (select auth.uid()) = user_id));

drop policy if exists packs_own_update on public.packs;
create policy packs_own_update on public.packs for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id and verified = false);

drop policy if exists packs_public_insert on public.packs;
create policy packs_public_insert on public.packs for insert
  to anon, authenticated
  with check ((user_id is null or (select auth.uid()) = user_id)
              and verified = false
              and coalesce(downloads, 0) = 0 and coalesce(votes, 0) = 0);

drop policy if exists packs_own_delete on public.packs;
create policy packs_own_delete on public.packs for delete
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists packs_storage_own_delete on storage.objects;
create policy packs_storage_own_delete on storage.objects for delete
  to authenticated
  using (bucket_id = any (array['packs', 'previews'])
         and (select auth.uid())::text = (storage.foldername(name))[1]);

-- 2. índice de la FK
create index if not exists idx_packs_user_id on public.packs (user_id);

-- 3. RPC: solo anon/authenticated (no PUBLIC)
revoke execute on function public.vote_pack(uuid, text, boolean) from public;
revoke execute on function public.increment_pack_downloads(uuid) from public;
grant execute on function public.vote_pack(uuid, text, boolean) to anon, authenticated;
grant execute on function public.increment_pack_downloads(uuid) to anon, authenticated;

-- 4. trigger de subida: poses con mayúsculas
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
       or exists (select 1 from unnest(new.poses) p where p !~ '^[A-Za-z0-9_-]{1,32}$')) then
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
