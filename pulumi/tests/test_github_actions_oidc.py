import unittest

from stacks.github_actions_oidc import (
    ADMINISTRATOR_ACCESS_POLICY_ARN,
    GITHUB_OIDC_CLIENT_ID,
    GITHUB_OIDC_PROVIDER_ARN,
    GITHUB_OIDC_URL,
    GITHUB_DEPLOY_ROLE_NAME,
    GITHUB_REPOSITORY_SUBJECT,
)


class GitHubActionsOidcTests(unittest.TestCase):
    def test_provider_uses_github_actions_issuer_and_sts_audience(self):
        self.assertEqual(GITHUB_OIDC_URL, "https://token.actions.githubusercontent.com")
        self.assertEqual(GITHUB_OIDC_CLIENT_ID, "sts.amazonaws.com")

    def test_trust_is_scoped_to_homelab_repository(self):
        self.assertEqual(GITHUB_REPOSITORY_SUBJECT, "repo:raypappa/homelab:*")
        self.assertEqual(
            GITHUB_OIDC_PROVIDER_ARN,
            "arn:aws:iam::297921527378:oidc-provider/"
            "token.actions.githubusercontent.com",
        )
        # cspell:ignore ABCC
        self.assertEqual(
            GITHUB_DEPLOY_ROLE_NAME, "GithubOIDC-Role1ABCC5F0-GwRXdWyF8x98"
        )
        self.assertEqual(
            ADMINISTRATOR_ACCESS_POLICY_ARN,
            "arn:aws:iam::aws:policy/AdministratorAccess",
        )


if __name__ == "__main__":
    unittest.main()
