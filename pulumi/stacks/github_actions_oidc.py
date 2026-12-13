"""Pulumi-managed AWS identity for GitHub Actions deployments."""

import pulumi_aws as aws


GITHUB_OIDC_URL = "https://token.actions.githubusercontent.com"
GITHUB_OIDC_CLIENT_ID = "sts.amazonaws.com"
GITHUB_REPOSITORY_SUBJECT = "repo:raypappa/homelab:*"
GITHUB_DEPLOY_ROLE_NAME = "GithubOIDC-Role1-4eAD82KebD2V"


def register_github_actions_oidc() -> None:
    """Manage the GitHub OIDC provider and its repository-scoped deploy role."""
    provider = aws.iam.OpenIdConnectProvider(
        "github-actions-oidc-provider",
        url=GITHUB_OIDC_URL,
        client_id_lists=[GITHUB_OIDC_CLIENT_ID],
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
    )

    aws.iam.RolePolicyAttachment(
        "github-actions-deploy-administrator-access",
        role=role.name,
        policy_arn=aws.iam.get_policy(name="AdministratorAccess").arn,
    )
