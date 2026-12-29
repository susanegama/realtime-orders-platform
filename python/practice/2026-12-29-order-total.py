quantity = int("2")
unit_price = 29.90
delivery_fee = 7.50
discount = 5.00

subtotal = quantity * unit_price
total = (subtotal + delivery_fee) - discount

print("Subtotal:", subtotal)   # 59.8
print("Total:", total)         # 67.3
print(type(total))             # <class 'float'>
