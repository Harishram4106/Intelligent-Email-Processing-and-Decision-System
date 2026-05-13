def build_product_reply(product_name, quantity):
    if quantity is None:
        return f"We currently do not have requirement data for {product_name}."

    return f"The current requirement for {product_name} is {quantity} units."
