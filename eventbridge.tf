resource "aws_cloudwatch_event_rule" "bpa_weakened" {
  name        = "tf-s3-block-public-access-removed-rule"
  description = "Fires when S3 Block Public Access is weakened or removed"

  event_pattern = jsonencode({
    source        = ["aws.s3"]
    "detail-type" = ["AWS API Call via CloudTrail"]
    detail = {
      eventSource = ["s3.amazonaws.com"]
      eventName   = ["DeleteBucketPublicAccessBlock", "PutBucketPublicAccessBlock"]
    }
  })
}

resource "aws_cloudwatch_event_target" "fixer" {
  rule      = aws_cloudwatch_event_rule.bpa_weakened.name
  target_id = "fixer-lambda"
  arn       = aws_lambda_function.fixer.arn
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fixer.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.bpa_weakened.arn
}