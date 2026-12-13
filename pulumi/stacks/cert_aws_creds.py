"""Narrowly-scoped AWS credentials for cert-manager Route 53 DNS-01.

This component creates a dedicated IAM user whose policy is limited to the
permissions cert-manager needs on its hosted zone:

- route53:ChangeResourceRecordSets / ListResourceRecordSets / GetChange on the
  hosted zone it is given and the Route53 ``change/*`` resource.

The hosted zone is looked up -- which also proves it exists -- and the partition
comes from the provider's own configuration.

The policy is deliberately narrow.  It does NOT include
``route53:TestDNSAnswer``, ``route53:ListHostedZonesByName``, ``iam:*``,
``AdministratorAccess``, or any access to any other hosted zone.  No OIDC
provider and no Pulumi-deploy role are created here.
"""

import pulumi
from pulumi_aws import get_partition, iam, route53


class CertManagerAwsCreds(pulumi.ComponentResource):
    """Create a narrow IAM user + access key for cert-manager Route 53 DNS-01.

    :param name: Name of the component, also the prefix of the resources it creates.
    :param hosted_zone_name: Name of the public Route53 hosted zone cert-manager
        will update, e.g. ``stoneydavis.com.``.  The zone is looked up, so a name
        that does not resolve to an existing public zone fails the deployment
        instead of quietly producing a policy scoped to a zone that is not there.
    :param opts: Options handed to the component resource.
    """

    # Exposed by the component for other stacks to consume.
    access_key_id: pulumi.Output
    secret_access_key: pulumi.Output

    def __init__(
        self,
        name: str,
        hosted_zone_name: str,
        opts: pulumi.ResourceOptions = None,
    ) -> None:
        super().__init__("cert:aws:creds", name, None, opts)

        # Look the hosted zone up instead of hardcoding its ARN.  This scopes
        # the policy to the zone that was asked for and validates it at the same
        # time: get_zone fails the deployment when no public zone with that name
        # exists.
        zone = route53.get_zone(name=hosted_zone_name, private_zone=False)

        # Partition comes from the provider's own credentials/configuration
        # rather than being pinned into the policy.
        partition = get_partition().partition

        # IAM user + access key pair for the cert-manager path.
        # The user is inherently a user, so the resource name carries no
        # redundant "-user" suffix.
        aws_creds = iam.User("cert-manager-aws-creds", name="cert-manager-aws-creds")
        access_key = iam.AccessKey(f"{name}-access-key", user=aws_creds.name)

        # --- Narrow policy -------------------------------------------------
        # Only the three Route53 actions needed for DNS-01, scoped to the
        # hosted zone that was looked up and the Route53 change/* resource.
        policy_doc = iam.get_policy_document(
            statements=[
                {
                    "effect": "Allow",
                    "actions": [
                        "route53:ChangeResourceRecordSets",
                        "route53:ListResourceRecordSets",
                        "route53:GetChange",
                    ],
                    "resources": [
                        zone.arn,
                        pulumi.Output.format("arn:{}:route53:::change/*", partition),
                    ],
                },
            ]
        )

        iam.UserPolicy(
            f"{name}-policy",
            name=f"{name}-policy",
            user=aws_creds.name,
            policy=policy_doc.json,
        )

        self.access_key_id = access_key.id
        self.secret_access_key = access_key.secret

        self.register_outputs(
            {
                "access_key_id": self.access_key_id,
                "secret_access_key": self.secret_access_key,
            }
        )
