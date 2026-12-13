"""Pulumi-managed AWS identity for GitHub Actions deployments."""

import pulumi
import pulumi_aws as aws


GITHUB_OIDC_URL = "https://token.actions.githubusercontent.com"
GITHUB_OIDC_CLIENT_ID = "sts.amazonaws.com"
GITHUB_REPOSITORY_SUBJECT = "repo:raypappa/homelab:*"
GITHUB_OIDC_PROVIDER_ARN = (
    "arn:aws:iam::297921527378:oidc-provider/token.actions.githubusercontent.com"
)
# cspell:ignore ABCC
GITHUB_DEPLOY_ROLE_NAME = "GithubOIDC-Role1ABCC5F0-GwRXdWyF8x98"
ADMINISTRATOR_ACCESS_POLICY_ARN = "arn:aws:iam::aws:policy/AdministratorAccess"


def register_github_actions_oidc() -> None:
    """Manage the GitHub OIDC provider and its repository-scoped deploy role."""
    provider = aws.iam.OpenIdConnectProvider(
        "github-actions-oidc-provider",
        url=GITHUB_OIDC_URL,
        client_id_lists=[GITHUB_OIDC_CLIENT_ID],
        opts=pulumi.ResourceOptions(import_=GITHUB_OIDC_PROVIDER_ARN),
    )

    assume_role_policy = aws.iam.get_policy_document(
        statements=[
            aws.iam.GetPolicyDocumentStatementArgs(
                effect="Allow",
                actions=["sts:AssumeRoleWithWebIdentity"],
                principals=[
                    aws.iam.GetPolicyDocumentStatementPrincipalArgs(
                        type="Federated",
                        identifiers=[provider.arn],
                    )
                ],
                conditions=[
                    aws.iam.GetPolicyDocumentStatementConditionArgs(
                        test="StringLike",
                        variable="token.actions.githubusercontent.com:sub",
                        values=[GITHUB_REPOSITORY_SUBJECT],
                    )
                ],
            )
        ]
    )

    role = aws.iam.Role(
        "github-actions-deploy-role",
        name=GITHUB_DEPLOY_ROLE_NAME,
        description="Used by GitHub Actions to deploy infrastructure",
        assume_role_policy=assume_role_policy.json,
        max_session_duration=3600,
        opts=pulumi.ResourceOptions(import_=GITHUB_DEPLOY_ROLE_NAME),
    )

    aws.iam.RolePolicyAttachment(
        "github-actions-deploy-administrator-access",
        role=role.name,
        policy_arn=ADMINISTRATOR_ACCESS_POLICY_ARN,
        opts=pulumi.ResourceOptions(
            import_=f"{GITHUB_DEPLOY_ROLE_NAME}/{ADMINISTRATOR_ACCESS_POLICY_ARN}"
        ),
    )
