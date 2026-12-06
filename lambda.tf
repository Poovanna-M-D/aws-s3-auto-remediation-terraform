data "archive_file" "fixer" {
  type        = "zip"
  source_file = "${path.module}/src/fix_public_access_block.py"
  output_path = "${path.module}/build/fix_public_access_block.zip"
}

resource "aws_lambda_function" "fixer" {
  function_name = "tf-fix-public-access-block"
  role          = aws_iam_role.fixer.arn
  runtime       = "python3.13"
  handler       = "fix_public_access_block.lambda_handler"
  timeout       = 3
  memory_size   = 128

  filename         = data.archive_file.fixer.output_path
  source_code_hash = data.archive_file.fixer.output_base64sha256

  environment {
    variables = {
      TOPIC_ARN = aws_sns_topic.alerts.arn
    }
  }
}