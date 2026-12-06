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
    R["IAM role<br/>one S3 action +<br/>publish to one topic"] -.-> L
```

## What Terraform builds

Nine resources, all with a `tf-` prefix so they could sit next to my hand-built ones.

| File | Resource | Name | Job |
| --- | --- | --- | --- |
| `sns.tf` | SNS topic | `tf-s3-policy-alerts` | Where the alert email is published |
| `sns.tf` | Email subscription | my address, from a variable | Sends the topic's messages to my inbox |
| `iam.tf` | IAM role | `tf-fix-public-access-block-role` | What the Lambda runs as |
| `iam.tf` | Policy attachment | `AWSLambdaBasicExecutionRole` | Lets the function write its logs |
| `iam.tf` | Inline policy | `tf-fix-and-notify-policy` | One S3 action and one SNS publish, nothing else |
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
