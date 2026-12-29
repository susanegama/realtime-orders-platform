quantity_text = "3"
unit_price_text = "18.50"
delivery_fee_text = "6.90"

subtotal = int(quantity_text) * float(unit_price_text)
total = float(subtotal) + float(delivery_fee_text)

print("Subtotal:", subtotal)   
print("Total:", total)         
print(type(total))          
