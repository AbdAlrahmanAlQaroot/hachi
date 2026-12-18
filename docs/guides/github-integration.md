# GitHub integration

Hachi's first native Git provider integration supports GitHub repository discovery,
repository metadata, branch listing, text-file reads, and pull-request context.

## Create an OAuth App (public repositories)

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

The OAuth App requests no additional scopes. This allows public profile and
public repository metadata access only. Hachi does not request the `repo`
or `public_repo` OAuth scopes.

## Private repositories

GitHub OAuth Apps cannot scope source-code access to read-only. The `repo` and
`public_repo` scopes include write capabilities. Do not add them to the default
Hachi OAuth flow.

For private repository access, use a GitHub App installation configured with
minimum permissions:
- Repository metadata: read-only.
- Repository contents: read-only.
- Pull requests: read-only, if pull-request access is required.
- Issues: read-only, if issue access is required.

Install the GitHub App only on the repositories that Hachi should access.
GitHub App installation-token exchange is a separate authentication path and
is not yet part of this OAuth App connector.

## Available tools

After connecting, Hachi exposes these tools in the lazy `github` tool group:

- `github_list_repositories`: list public repositories visible to the connected account.
- `github_get_repository`: inspect repository metadata.
- `github_list_branches`: list branches.
- `github_read_file`: read UTF-8 text files (200 KB maximum).
- `github_list_pull_requests`: list pull requests.
- `github_get_pull_request`: read pull-request details.

These tools are read-only. Pushes, branch creation, commits, comments, approvals,
and merges are intentionally not enabled by this integration yet.

## Disconnect

Use **Integrations → GitHub → Disconnect**. Hachi deletes its locally stored OAuth
token. If you need to revoke the application authorization itself, also remove it
from GitHub's **Settings → Applications → Authorized OAuth Apps** page.
