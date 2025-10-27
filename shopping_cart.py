from database import SessionLocal, CartItem


class Product:
    def __init__(self, name, price):
        self.name = name
        self.price = price


class ShoppingCart:
    def __init__(self):
        self.db = SessionLocal()

    def add_item(self, product: Product, quantity:int=1):
        item = CartItem(name=product.name, price=product.price, quantity=quantity)
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)

    def remove_item(self, product_name: str ):
        item=self.db.query(CartItem).filter(CartItem.name==product_name).first()
        if item:
            self.db.delete(item)
            self.db.commit()
            return True
        return False

    def view_cart(self):
        
        items=self.db.query(CartItem).all()
        total=sum(i.price * i.quantity for i in items)
        data=[
            {
                'id':i.id,
                'name':i.name,
                'price':i.price,
                'quantity':i.quantity,
                'subtotal':i.price * i.quantity,
            }
            for i in items
        ]
        return{'items':data,'total':total}

    def clear_cart(self):
        self.db.query(CartItem).delete()
        self.db.commit()
       
