PRODUCT_DB = {
    "keyboard": 120,
    "mouse": 250,
    "printer": 40
}

def get_product_requirement(product_name):
    if not product_name:
        return 100

    return PRODUCT_DB.get(product_name.lower(), 100)
