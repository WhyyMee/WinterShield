def handler(event, context):
    import ortools

    return {"ortools": ortools.__version__, "scope": "dependency smoke only"}
