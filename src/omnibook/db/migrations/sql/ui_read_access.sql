-- Secure read access for the administrator-only membership directory fields.
-- The runtime role may read only usernames of users who belong to the active
-- tenant; global users outside that tenant remain hidden by row-level security.
ALTER TABLE omnibook."Users" ENABLE ROW LEVEL SECURITY;

CREATE POLICY read_tenant_members ON omnibook."Users"
 FOR SELECT TO omnibook_app
 USING (
  omnibook.ctx_tenant() IS NOT NULL
  AND omnibook.tenant_access()
  AND omnibook.has_role(omnibook.ctx_tenant(), omnibook.ctx_user(), ARRAY['ADMIN'])
  AND EXISTS (
   SELECT 1 FROM omnibook."TenantMemberships" m
   WHERE m.tenant_id = omnibook.ctx_tenant() AND m.user_id = "Users".id
  )
 );

REVOKE ALL ON omnibook."Users" FROM omnibook_app;
GRANT SELECT(id, username) ON omnibook."Users" TO omnibook_app;
