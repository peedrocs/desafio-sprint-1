import boto3


def lambda_handler(event, context):
    s3 = boto3.client("s3")
    try:
        s3.delete_object(Bucket="desafio1-pedro-018687644390", Key="raw/teste.txt")
        return "PERMITIDO"
    except Exception as e:
        print("NEGADO:", e)
        return f"NEGADO: {e}"