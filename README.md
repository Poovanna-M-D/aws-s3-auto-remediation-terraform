# AWS S3 Auto-Remediation with Terraform

The same S3 auto-fix as my project 4, rebuilt as code. If anyone in my account weakens a bucket's Block Public Access settings, a Lambda function turns all four settings back on within seconds and emails me what happened. This time the whole thing is created by `terraform apply` instead of by clicking in the console.

This is the fifth project in my move into AWS cloud security. It rebuilds [aws-s3-auto-remediation](https://github.com/Poovanna-M-D/aws-s3-auto-remediation), which I did by hand. It also relies on the CloudTrail setup from [aws-account-security-starter](https://github.com/Poovanna-M-D/aws-account-security-starter).

## Why I rebuilt it in Terraform

Building something by hand teaches me how it works, but it is hard to repeat and hard to review. As code, the setup is written down in a few small files, I can read exactly what will change before it changes (`terraform plan`), and I can remove everything cleanly (`terraform destroy`).

## Architecture

```mermaid
flowchart LR
    A["Someone weakens<br/>Block Public Access<br/>on a bucket"] --> CT["CloudTrail"]
    CT --> EB["EventBridge rule<br/>Put or Delete<br/>PublicAccessBlock"]
    EB --> L["Lambda (Python)<br/>turns all 4 settings on"]
    L --> S3["Bucket fixed"]
    L --> SNS["SNS topic"]
    SNS --> M["Email: what, who,<br/>from where, result"]
    R["IAM role<br/>one S3 action, publish to one<br/>topic, use one encryption key"] -.-> L
```

## What Terraform builds

Nine resources, all with a `tf-` prefix so they could sit next to my hand-built ones.

| File | Resource | Name | Job |
| --- | --- | --- | --- |
| `sns.tf` | SNS topic | `tf-s3-policy-alerts` | Where the alert email is published, encrypted with the AWS-managed SNS key |
| `sns.tf` | Email subscription | my address, from a variable | Sends the topic's messages to my inbox |
| `iam.tf` | IAM role | `tf-fix-public-access-block-role` | What the Lambda runs as |
| `iam.tf` | Policy attachment | `AWSLambdaBasicExecutionRole` | Lets the function write its logs |
| `iam.tf` | Inline policy | `tf-fix-and-notify-policy` | One S3 action, one SNS publish and use of one encryption key, nothing else |
| `lambda.tf` | Lambda function | `tf-fix-public-access-block` (Python 3.13) | Turns the settings back on and sends the email ([code](src/fix_public_access_block.py)) |
| `eventbridge.tf` | EventBridge rule | `tf-s3-block-public-access-removed-rule` | Matches `PutBucketPublicAccessBlock` and `DeleteBucketPublicAccessBlock` |
| `eventbridge.tf` | Rule target | `fixer-lambda` | Sends matching events to the function |
| `eventbridge.tf` | Lambda permission | `AllowEventBridgeInvoke` | Lets EventBridge call the function |

Other files:

- `main.tf`: Terraform and provider versions, the Sydney region (`ap-southeast-2`), and one output that shows which identity Terraform is using
- `variables.tf`: one input, `alert_email`
- `terraform.tfvars.example`: a template for the real `terraform.tfvars`, which I keep off GitHub
- `.terraform.lock.hcl`: pins the provider versions
- `.gitignore`: keeps state files, `terraform.tfvars`, the `.terraform` folder and the built zip out of the repo

## Things that are different from the console version

- **A Lambda permission is needed.** In the console, adding a Lambda as a rule target also gives EventBridge permission to call it. In Terraform that is a separate resource (`aws_lambda_permission`), and without it the rule fires but nothing runs.
- **The code is zipped by Terraform.** The `archive_file` data source zips `src/fix_public_access_block.py`. If the code changes, the hash changes and Terraform updates the function.
- **The topic ARN is passed in automatically.** The role policy and the function's `TOPIC_ARN` variable both point at `aws_sns_topic.alerts.arn`, so nothing is copied by hand. Terraform also works out the build order from those references.
- **The email still needs one click.** Terraform creates the subscription, but AWS sends a confirmation email that I have to confirm myself.

## How to run it

You need Terraform 1.5 or newer, the AWS CLI signed in to an account, and Python is not needed locally.

1. Copy `terraform.tfvars.example` to `terraform.tfvars` and put your own email address in it.
2. Run `terraform init`, then `terraform plan` and read the plan.
3. Run `terraform apply` and type `yes`.
4. Click the link in the confirmation email from AWS.

I signed in with `aws login`, so no access keys are stored in any file.

## How I tested it

I used a throwaway bucket, `poovanna-tf-test1`. Before testing, I disabled my hand-built rule from project 4 so that only the Terraform version could fire. Otherwise one change would send two emails.

| Test | Event recorded | Result |
| --- | --- | --- |
| `aws s3api delete-public-access-block` in CloudShell | `DeleteBucketPublicAccessBlock` | One email saying FIXED, all four settings back to `true` |
| Unticked Block all public access in the console | `PutBucketPublicAccessBlock`, all false | One email saying FIXED, Block all public access back On |

## Scanning my own code with Checkov

After the first version worked, I ran [Checkov](https://www.checkov.io/) on the Terraform code to see what a security scanner would say about it.

| | Passed | Failed |
| --- | --- | --- |
| First scan | 22 | 7 |
| After my fix | 23 | 6 |

**What I fixed.** The SNS topic was not encrypted (`CKV_AWS_26`). I added `kms_master_key_id = "alias/aws/sns"` to the topic in `sns.tf`, which uses the free AWS-managed key. An encrypted topic also needs the publisher to be allowed to use the key, so I added `kms:GenerateDataKey` and `kms:Decrypt` to the Lambda's inline policy in `iam.tf`, limited to that one key. The key is found with a `data "aws_kms_alias"` lookup, so no ARN is typed by hand. I then repeated the CloudShell test with a new throwaway bucket and still got exactly one FIXED email.

**What I chose not to fix.** The six remaining findings are all about the Lambda function. I decided to leave them for this project:

| Finding | Why I skipped it |
| --- | --- |
| No dead letter queue (`CKV_AWS_116`) | One small function with a simple job, and a DLQ adds more resources than it is worth here |
| Not inside a VPC (`CKV_AWS_117`) | It only calls AWS APIs (S3 and SNS), and a VPC would need extra networking for no gain |
| No concurrency limit (`CKV_AWS_115`) | Protects shared capacity, which is not a real risk in my personal account |
| No code signing (`CKV_AWS_272`) | I deploy straight from Terraform and have no signing pipeline |
| Environment variable not encrypted with my own key (`CKV_AWS_173`) | The only variable is the topic ARN, which is not a secret |
| X-Ray tracing off (`CKV_AWS_50`) | A debugging aid, not needed for a function this small |

In a production setup, some of these, like the DLQ and tracing, could be worth adding.

## Screenshots

Account IDs, emails, IP addresses and ARNs are hidden with gray boxes.

- `docs/screenshots/01` to `10`: building it step by step. Each piece has a plan and an apply, and the last shot is `terraform state list`
- `docs/screenshots/11`: EventBridge rules, with the old hand-built rule disabled and the `tf-` rule enabled
- `docs/screenshots/12` and `13`: the CloudShell test and its email
- `docs/screenshots/14` to `16`: the console test, from Off, to the email, to On again

## What I learned

- `terraform plan` shows exactly what will be created before anything happens, which made each step easy to check.
- Terraform works out the order from references, so the role policy waits for the topic without me saying so.
- Things the console does quietly, like allowing EventBridge to call a Lambda, have to be written out in code.
- State files hold account details, so they stay on my laptop and out of Git.
- Encrypting an SNS topic is not just one line. The thing that publishes to it also needs permission to use the key, otherwise the alert would fail.
- A scanner like Checkov gives a list of findings, but not all of them need fixing. Each one needs a decision, and the reason is worth writing down.
- Running a hand-built and a coded version side by side means they both react to the same event. I turned one off to test cleanly.

## Limitations and next steps

- Terraform state is kept on my laptop. A team would store it remotely with locking.
- Covers every bucket in my account, but only in Sydney
- Watches bucket-level Block Public Access only, not account-level settings
- Fixes one kind of change. Public policies, ACLs and objects are not handled

## Cleanup

`terraform destroy` removes all nine resources. The test bucket was created by hand, so I delete it separately.

## Docs

- `docs/notes.pdf`: short revision notes for this project
