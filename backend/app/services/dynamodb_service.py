import boto3
from app.config import settings


def resource():
    return boto3.resource("dynamodb", region_name=settings.aws_region)


def table():
    if not settings.recipes_table:
        raise RuntimeError("DynamoDB table is not configured")
    return resource().Table(settings.recipes_table)


def put(item: dict):
    table().put_item(Item=item)


def get(owner_id: str, recipe_id: str):
    return table().get_item(Key={"owner_id": owner_id, "recipe_id": recipe_id}, ConsistentRead=True).get("Item")


def by_recipe_id(recipe_id: str):
    response = table().query(IndexName="recipe-id-index", KeyConditionExpression="recipe_id = :rid", ExpressionAttributeValues={":rid": recipe_id}, Limit=1)
    items = response.get("Items", [])
    return items[0] if items else None


def list_for_owner(owner_id: str):
    response = table().query(KeyConditionExpression="owner_id = :owner", ExpressionAttributeValues={":owner": owner_id}, ScanIndexForward=False)
    return response.get("Items", [])


def update(owner_id: str, recipe_id: str, values: dict):
    names = {f"#k{i}": key for i, key in enumerate(values)}
    vals = {f":v{i}": value for i, value in enumerate(values.values())}
    expression = "SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(values)))
    return table().update_item(Key={"owner_id": owner_id, "recipe_id": recipe_id}, UpdateExpression=expression, ExpressionAttributeNames=names, ExpressionAttributeValues=vals, ConditionExpression="attribute_exists(recipe_id)", ReturnValues="ALL_NEW")["Attributes"]


def delete(owner_id: str, recipe_id: str):
    return table().delete_item(Key={"owner_id": owner_id, "recipe_id": recipe_id}, ReturnValues="ALL_OLD").get("Attributes")
