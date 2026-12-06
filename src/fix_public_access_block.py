import os
import boto3

s3 = boto3.client("s3")
sns = boto3.client("sns")

SETTINGS = [
    "BlockPublicAcls",
    "IgnorePublicAcls",
    "BlockPublicPolicy",
    "RestrictPublicBuckets",
]


def lambda_handler(event, context):
    d = event.get("detail", {})
    action = d.get("eventName", "unknown")
    params = d.get("requestParameters") or {}
    bucket = params.get("bucketName")
    who = d.get("userIdentity", {}).get("arn", "unknown")
    ip = d.get("sourceIPAddress", "unknown")
    when = d.get("eventTime", "unknown")

    if not bucket:
        return {"status": "no bucket name in event"}

    # Ignore calls that failed (nothing changed)
    if d.get("errorCode"):
        return {"status": "ignored: the call failed"}

    # A Put that leaves all four settings on is harmless. This also stops
    # my own fix from triggering this function again in a loop.
    if action == "PutBucketPublicAccessBlock":
        cfg = params.get("PublicAccessBlockConfiguration") or {}
        if all(cfg.get(s) is True for s in SETTINGS):
            return {"status": "ignored: all four settings are on"}

    try:
        s3.put_public_access_block(
            Bucket=bucket,
            PublicAccessBlockConfiguration={s: True for s in SETTINGS},
        )
        result = "FIXED: Block Public Access turned back on (all 4 settings)"
    except Exception as e:
        result = f"FIX FAILED: {e}"

    message = (
        "BLOCK PUBLIC ACCESS WAS WEAKENED\n"
        "--------------------------------\n"
        f"What:   {action}\n"
        f"Bucket: {bucket}\n"
        f"Who:    {who}\n"
        f"From:   {ip}\n"
        f"When:   {when} (UTC)\n"
        f"Result: {result}\n"
    )

    sns.publish(
        TopicArn=os.environ["TOPIC_ARN"],
        Subject=f"AUTO-FIX: Block Public Access on {bucket}"[:100],
        Message=message,
    )
    return {"status": result}