# Git provider integrations

Hachi's first native Git provider release supports GitHub and GitLab account
connections, repository/project discovery, branch listing, source-file reads,
and pull-request / merge-request context. All provider tools in this release
are read-only.

## GitHub

### Create an OAuth App

1. Open **GitHub → Settings → Developer settings → OAuth Apps → New OAuth App**.
2. Set the application homepage to your Hachi URL.
3. Set the authorization callback URL to
   `http://localhost:8787/integrations/oauth/callback` for a local gateway.
   For a hosted gateway, use the exact value produced by
   `HACHI_OAUTH_REDIRECT_BASE` plus `/integrations/oauth/callback`.
4. Put the OAuth App client ID and client secret in the Hachi process environment:

   ```bash
   HACHI_OAUTH_GITHUB_CLIENT_ID=your-client-id
   HACHI_OAUTH_GITHUB_CLIENT_SECRET=your-client-secret
   ```

5. Restart Hachi, open **Integrations**, and select **Connect** on GitHub.

The OAuth App requests no additional scopes. Hachi's current GitHub connection
supports public repository data only. It does not request the `repo` or
`public_repo` scopes.

### Private repositories

GitHub OAuth Apps cannot scope source-code access to read-only. The `repo` and
`public_repo` scopes include write capabilities. Do not add them to Hachi's
default OAuth flow.

Private repository access is not included in this implementation. A follow-up
GitHub App integration should use selected-repository installation access and
read-only Contents, Metadata, Pull requests, and Issues permissions.

## GitLab

### Create an OAuth application

1. Open **GitLab → Preferences → Applications** (or the relevant group's
   application settings).
2. Create an OAuth application with the Hachi callback URL:
   `http://localhost:8787/integrations/oauth/callback` for a local gateway,
   or `<HACHI_OAUTH_REDIRECT_BASE>/integrations/oauth/callback` when hosted.
3. Enable the `read_user`, `read_api`, and `offline_access` scopes.
4. Put the application ID and secret in Hachi's process environment:

   ```bash
   HACHI_OAUTH_GITLAB_CLIENT_ID=your-application-id
   HACHI_OAUTH_GITLAB_CLIENT_SECRET=your-application-secret
   ```

5. Restart Hachi, open **Integrations**, and select **Connect** on GitLab.

Hachi uses the read-only `read_api` scope and `offline_access` for refresh
tokens. Expiring GitLab access tokens are refreshed by the provider client.

## Available agent tools

### GitHub

- `github_list_repositories`: list public repositories for the connected account.
- `github_get_repository`: inspect repository metadata.
- `github_list_branches`: list repository branches.
- `github_read_file`: read a UTF-8 text file (200 KB maximum).
- `github_list_pull_requests`: list pull requests.
- `github_get_pull_request`: read pull-request metadata and description.

### GitLab

- `gitlab_list_projects`: list projects where the connected account is a member.
- `gitlab_get_project`: inspect project metadata by ID or full path.
- `gitlab_list_branches`: list project branches.
- `gitlab_read_file`: read a UTF-8 text file (200 KB maximum).
- `gitlab_list_merge_requests`: list merge requests.
- `gitlab_get_merge_request`: read merge-request metadata and description.

The GitLab client accepts numeric project IDs or full namespace paths such as
`group/subgroup/project`. Repository content paths are URL-encoded safely.

## Permissions and safety

Provider connections are stored in Hachi's existing encrypted credential store.
The frontend displays connection state and lets users connect or disconnect
through the existing **Integrations** screen.

Both provider toolsets are read-only. Hachi does not push commits, create or
delete branches, open or merge pull requests, comment, approve, or change
repository settings in this release.

## Disconnect

Use **Integrations → GitHub/GitLab → Disconnect**. Hachi deletes its locally
stored OAuth tokens. Revoke Hachi's authorization from the provider's
**Authorized applications** settings to also remove the provider-side grant.
