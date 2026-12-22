def saving(base, age):
    if age < 18:
        return base // 2
    if age >= 65:
        return base // 4
    return 0
