# Unreal Build Server Image

Builds an EC2 Image Builder AMI for an Unreal Engine build server

## Architecture

![Unreal Build Server Image architecture diagram](architecture.png)

## Required IAM policy

The GitHub Actions role needs this policy and no AWS managed policies. Replace `[Region]` and `[AccountId]` with your own values.

```
{
	"Version": "2012-10-17",
	"Statement": [
		{
			"Sid": "ManageCloudFormationStacks",
			"Effect": "Allow",
			"Action": [
				"cloudformation:CreateChangeSet",
				"cloudformation:DeleteChangeSet",
				"cloudformation:DescribeChangeSet",
				"cloudformation:ExecuteChangeSet",
				"cloudformation:DescribeStacks",
				"cloudformation:DescribeStackEvents",
				"cloudformation:DeleteStack"
			],
			"Resource": [
				"arn:aws:cloudformation:[Region]:[AccountId]:stack/Unreal*/*",
				"arn:aws:cloudformation:[Region]:[AccountId]:changeSet/*/*"
			]
		},
		{
			"Sid": "UseServerlessTransform",
			"Effect": "Allow",
			"Action": "cloudformation:CreateChangeSet",
			"Resource": "arn:aws:cloudformation:[Region]:aws:transform/Serverless-2016-10-31"
		},
		{
			"Sid": "ReadCloudFormation",
			"Effect": "Allow",
			"Action": [
				"cloudformation:DescribeEvents",
				"cloudformation:GetTemplateSummary"
			],
			"Resource": "*"
		},
		{
			"Sid": "PublishToSNS",
			"Effect": "Allow",
			"Action": "SNS:Publish",
			"Resource": "arn:aws:sns:[Region]:[AccountId]:UnrealBuildServerImage"
		},
		{
			"Sid": "ManageIAM",
			"Effect": "Allow",
			"Action": [
				"iam:CreateRole",
				"iam:DeleteRole",
				"iam:GetRole",
				"iam:TagRole",
				"iam:UpdateAssumeRolePolicy",
				"iam:PutRolePolicy",
				"iam:GetRolePolicy",
				"iam:DeleteRolePolicy",
				"iam:ListRolePolicies",
				"iam:ListAttachedRolePolicies",
				"iam:ListInstanceProfilesForRole",
				"iam:CreateInstanceProfile",
				"iam:DeleteInstanceProfile",
				"iam:GetInstanceProfile",
				"iam:AddRoleToInstanceProfile",
				"iam:RemoveRoleFromInstanceProfile"
			],
			"Resource": [
				"arn:aws:iam::[AccountId]:role/executionServiceEC2Role/WindowsServer2025-Unreal-Engine-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerBaseImageStack-LowerCaseLambdaRole-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerRunnerTo-GitHubRunnerTokenLambdaRo-*",
				"arn:aws:iam::[AccountId]:instance-profile/WindowsServer2025-Unreal-Engine-*"
			]
		},
		{
			"Sid": "AttachKnownManagedPolicies",
			"Effect": "Allow",
			"Action": [
				"iam:AttachRolePolicy",
				"iam:DetachRolePolicy"
			],
			"Resource": [
				"arn:aws:iam::[AccountId]:role/executionServiceEC2Role/WindowsServer2025-Unreal-Engine-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerBaseImageStack-LowerCaseLambdaRole-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerRunnerTo-GitHubRunnerTokenLambdaRo-*"
			],
			"Condition": {
				"ArnEquals": {
					"iam:PolicyARN": [
						"arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore",
						"arn:aws:iam::aws:policy/EC2InstanceProfileForImageBuilder",
						"arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
					]
				}
			}
		},
		{
			"Sid": "PassStackRoles",
			"Effect": "Allow",
			"Action": "iam:PassRole",
			"Resource": [
				"arn:aws:iam::[AccountId]:role/executionServiceEC2Role/WindowsServer2025-Unreal-Engine-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerBaseImageStack-LowerCaseLambdaRole-*",
				"arn:aws:iam::[AccountId]:role/UnrealBuildServerRunnerTo-GitHubRunnerTokenLambdaRo-*"
			],
			"Condition": {
				"StringEquals": {
					"iam:PassedToService": [
						"ec2.amazonaws.com",
						"lambda.amazonaws.com"
					]
				}
			}
		},
		{
			"Sid": "CreateServiceLinkedRole",
			"Effect": "Allow",
			"Action": "iam:CreateServiceLinkedRole",
			"Resource": "arn:aws:iam::*:role/aws-service-role/spotfleet.amazonaws.com/AWSServiceRoleForEC2SpotFleet",
			"Condition": {
				"StringLike": {
					"iam:AWSServiceName": "spotfleet.amazonaws.com"
				}
			}
		},
		{
			"Sid": "ManageImageBuilder",
			"Effect": "Allow",
			"Action": [
				"imagebuilder:CreateComponent",
				"imagebuilder:GetComponent",
				"imagebuilder:DeleteComponent",
				"imagebuilder:CreateImageRecipe",
				"imagebuilder:GetImageRecipe",
				"imagebuilder:DeleteImageRecipe",
				"imagebuilder:CreateInfrastructureConfiguration",
				"imagebuilder:GetInfrastructureConfiguration",
				"imagebuilder:UpdateInfrastructureConfiguration",
				"imagebuilder:DeleteInfrastructureConfiguration",
				"imagebuilder:CreateDistributionConfiguration",
				"imagebuilder:GetDistributionConfiguration",
				"imagebuilder:UpdateDistributionConfiguration",
				"imagebuilder:DeleteDistributionConfiguration",
				"imagebuilder:CreateImagePipeline",
				"imagebuilder:GetImagePipeline",
				"imagebuilder:UpdateImagePipeline",
				"imagebuilder:DeleteImagePipeline",
				"imagebuilder:StartImagePipelineExecution",
				"imagebuilder:GetImage"
			],
			"Resource": [
				"arn:aws:imagebuilder:[Region]:[AccountId]:component/install-*",
				"arn:aws:imagebuilder:[Region]:[AccountId]:image-recipe/windowsserver2025-unreal-engine-*",
				"arn:aws:imagebuilder:[Region]:[AccountId]:infrastructure-configuration/windowsserver2025-unreal-engine-*",
				"arn:aws:imagebuilder:[Region]:[AccountId]:distribution-configuration/windowsserver2025-unreal-engine-*",
				"arn:aws:imagebuilder:[Region]:[AccountId]:image-pipeline/windowsserver2025-unreal-engine-*",
				"arn:aws:imagebuilder:[Region]:[AccountId]:image/windowsserver2025-unreal-engine-*"
			]
		},
		{
			"Sid": "ReadAwsParentImages",
			"Effect": "Allow",
			"Action": "imagebuilder:GetImage",
			"Resource": "arn:aws:imagebuilder:[Region]:aws:image/*"
		},
		{
			"Sid": "ManageLambdaFunctions",
			"Effect": "Allow",
			"Action": [
				"lambda:CreateFunction",
				"lambda:DeleteFunction",
				"lambda:GetFunction",
				"lambda:GetFunctionConfiguration",
				"lambda:UpdateFunctionCode",
				"lambda:UpdateFunctionConfiguration",
				"lambda:GetFunctionCodeSigningConfig",
				"lambda:GetFunctionRecursionConfig",
				"lambda:GetRuntimeManagementConfig",
				"lambda:ListTags",
				"lambda:TagResource",
				"lambda:UntagResource",
				"lambda:InvokeFunction"
			],
			"Resource": [
				"arn:aws:lambda:[Region]:[AccountId]:function:lowercase-string",
				"arn:aws:lambda:[Region]:[AccountId]:function:github-runner-token"
			]
		},
		{
			"Sid": "ReadLambdaAccountSettings",
			"Effect": "Allow",
			"Action": "lambda:GetAccountSettings",
			"Resource": "*"
		},
		{
			"Sid": "ManageLogBucket",
			"Effect": "Allow",
			"Action": [
				"s3:CreateBucket",
				"s3:Get*",
				"s3:List*",
				"s3:Put*"
			],
			"Resource": "arn:aws:s3:::unreal-build-server-image-logs"
		},
		{
			"Sid": "UploadLambdaPackages",
			"Effect": "Allow",
			"Action": [
				"s3:PutObject",
				"s3:GetObject",
				"s3:GetObjectVersion"
			],
			"Resource": "arn:aws:s3:::unreal-build-server-files/runner-token-lambda/*"
		},
		{
			"Sid": "ListLambdaPackages",
			"Effect": "Allow",
			"Action": "s3:ListBucket",
			"Resource": "arn:aws:s3:::unreal-build-server-files",
			"Condition": {
				"StringLike": {
					"s3:prefix": "runner-token-lambda/*"
				}
			}
		},
		{
			"Sid": "ManageGitHubAppSecret",
			"Effect": "Allow",
			"Action": [
				"secretsmanager:CreateSecret",
				"secretsmanager:DescribeSecret",
				"secretsmanager:PutSecretValue"
			],
			"Resource": "arn:aws:secretsmanager:[Region]:[AccountId]:secret:/github/actions/runner-app-*"
		}
	]
}
```

## Related writing

I wrote about this repository on my blog:
- [Automated Unreal Engine Build Server on AWS Part 1: Base AMI](https://blog.maceage.com/posts/2026/automated-unreal-engine-build-server-on-aws-1/)
- [Automated Unreal Engine Build Server on AWS Part 2: Unreal AMI](https://blog.maceage.com/posts/2026/automated-unreal-engine-build-server-on-aws-2/)
- [Automated Unreal Engine Build Server on AWS Part 3: Build](https://blog.maceage.com/posts/2026/automated-unreal-engine-build-server-on-aws-3/)