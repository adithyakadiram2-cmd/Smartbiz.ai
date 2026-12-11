import os, csv, io
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change-this-secret-before-deploying')
db_url = os.getenv('DATABASE_URL', 'sqlite:///smartbiz.db')
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please sign in to access the business dashboard.'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    def set_password(self, value): self.password_hash = generate_password_hash(value)
    def check_password(self, value): return check_password_hash(self.password_hash, value)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sku = db.Column(db.String(60), unique=True, nullable=False)
    category = db.Column(db.String(80), default='General')
    price = db.Column(db.Float, nullable=False, default=0)
    stock = db.Column(db.Integer, nullable=False, default=0)
    low_stock_at = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=True)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    total = db.Column(db.Float, nullable=False)
    customer = db.Column(db.String(120), default='Walk-in customer')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    product = db.relationship('Product')

class FAQ(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(300), nullable=False)
    answer = db.Column(db.Text, nullable=False)
    keywords = db.Column(db.String(300), default='')

class Setting(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(300), nullable=False)

@login_manager.user_loader
def load_user(user_id): return db.session.get(User, int(user_id))

def setting(key, default=''):
    item = db.session.get(Setting, key)
    return item.value if item else default

def business_name(): return setting('business_name', 'SmartBiz Store')

def money(value): return f'₹{value:,.2f}'
app.jinja_env.filters['money'] = money

@app.context_processor
def inject_globals():
    return {'business_name': business_name(), 'today': date.today()}

def seed_data():
    if not User.query.first():
        admin=User(username=os.getenv('ADMIN_USERNAME','admin'))
        admin.set_password(os.getenv('ADMIN_PASSWORD','SmartBiz@123'))
        db.session.add(admin)
    if not Setting.query.first():
        db.session.add_all([Setting(key='business_name',value=os.getenv('BUSINESS_NAME','SmartBiz Store')), Setting(key='business_type',value='Retail')])
    if not Product.query.first():
        db.session.add_all([
            Product(name='Blue Ball Pen',sku='PEN-001',category='Stationery',price=10,stock=50,low_stock_at=10),
            Product(name='A4 Notebook',sku='NOTE-001',category='Stationery',price=55,stock=24,low_stock_at=5),
            Product(name='USB Cable',sku='USB-001',category='Accessories',price=149,stock=4,low_stock_at=5),
            Product(name='Water Bottle',sku='BOT-001',category='Accessories',price=199,stock=18,low_stock_at=5)])
    if not FAQ.query.first():
        db.session.add_all([
            FAQ(question='What are your opening hours?',answer='We are open Monday to Saturday, 9 AM to 8 PM.',keywords='hours timing open close'),
            FAQ(question='Do you accept online payments?',answer='Yes. We accept UPI and other digital payments at checkout.',keywords='payment upi online cash'),
            FAQ(question='Can I return a product?',answer='Please bring the bill and unused product within 7 days. Store policy applies.',keywords='return refund exchange')])
    db.session.commit()

@app.route('/health')
def health(): return {'status':'ok','app':'SmartBiz AI'}, 200

@app.route('/login', methods=['GET','POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('dashboard'))
    if request.method=='POST':
        user=User.query.filter_by(username=request.form.get('username','').strip()).first()
        if user and user.check_password(request.form.get('password','')):
            login_user(user, remember=True); return redirect(url_for('dashboard'))
        flash('Incorrect username or password.','error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout(): logout_user(); return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    products=Product.query.order_by(Product.name).all()
    sales=Sale.query.order_by(Sale.created_at.desc()).limit(8).all()
    today_start=datetime.combine(date.today(), datetime.min.time())
    today_sales=Sale.query.filter(Sale.created_at>=today_start).all()
    revenue=sum(s.total for s in today_sales)
    low=Product.query.filter(Product.stock<=Product.low_stock_at).order_by(Product.stock).all()
    return render_template('dashboard.html', products=products, sales=sales, revenue=revenue,
      today_count=len(today_sales), low=low, inventory_value=sum(p.stock*p.price for p in products), total_units=sum(p.stock for p in products))

@app.route('/products', methods=['GET','POST'])
@login_required
def products():
    if request.method=='POST':
        try:
            name=request.form['name'].strip(); sku=request.form['sku'].strip().upper()
            price=float(request.form['price']); stock=int(request.form['stock']); threshold=int(request.form.get('low_stock_at',5))
            if not name or not sku or price<0 or stock<0 or threshold<0: raise ValueError()
            if Product.query.filter_by(sku=sku).first(): flash('SKU already exists. Use a unique SKU.','error')
            else:
                db.session.add(Product(name=name,sku=sku,category=request.form.get('category','General').strip() or 'General',price=price,stock=stock,low_stock_at=threshold))
                db.session.commit(); flash('Product added successfully.','success')
        except (ValueError,KeyError): flash('Please enter valid product details.','error')
        return redirect(url_for('products'))
    return render_template('products.html', products=Product.query.order_by(Product.name).all())

@app.route('/products/<int:pid>/edit', methods=['POST'])
@login_required
def edit_product(pid):
    p=Product.query.get_or_404(pid)
    try:
        p.name=request.form['name'].strip(); p.category=request.form.get('category','General').strip()
        p.price=float(request.form['price']); p.stock=int(request.form['stock']); p.low_stock_at=int(request.form.get('low_stock_at',5))
        if not p.name or min(p.price,p.stock,p.low_stock_at)<0: raise ValueError()
        db.session.commit(); flash('Product updated.','success')
    except (ValueError,KeyError): db.session.rollback(); flash('Invalid product details.','error')
    return redirect(url_for('products'))

@app.route('/products/<int:pid>/delete', methods=['POST'])
@login_required
def delete_product(pid):
    p=Product.query.get_or_404(pid)
    if Sale.query.filter_by(product_id=p.id).first():
        flash('This product has sales history and cannot be deleted. Set its stock to zero instead.','error')
    else: db.session.delete(p); db.session.commit(); flash('Product deleted.','success')
    return redirect(url_for('products'))

@app.route('/sales', methods=['GET','POST'])
@login_required
def sales():
    if request.method=='POST':
        try:
            p=Product.query.get(int(request.form['product_id'])); qty=int(request.form['quantity'])
            customer=request.form.get('customer','').strip() or 'Walk-in customer'
            if not p or qty<=0: raise ValueError()
            if p.stock<qty: flash(f'Not enough stock. Only {p.stock} units available.','error')
            else:
                sale=Sale(product_id=p.id,product_name=p.name,quantity=qty,unit_price=p.price,total=p.price*qty,customer=customer)
                p.stock-=qty; db.session.add(sale); db.session.commit(); flash(f'Sale recorded: {qty} × {p.name}.','success')
        except (ValueError,KeyError): flash('Please select a product and valid quantity.','error')
        return redirect(url_for('sales'))
    return render_template('sales.html', sales=Sale.query.order_by(Sale.created_at.desc()).limit(100).all(), products=Product.query.filter(Product.stock>0).order_by(Product.name).all())

@app.route('/faq', methods=['GET','POST'])
@login_required
def faq():
    if request.method=='POST':
        q=request.form.get('question','').strip(); a=request.form.get('answer','').strip(); k=request.form.get('keywords','').strip()
        if q and a: db.session.add(FAQ(question=q,answer=a,keywords=k)); db.session.commit(); flash('FAQ added.','success')
        else: flash('Question and answer are required.','error')
        return redirect(url_for('faq'))
    return render_template('faq.html', faqs=FAQ.query.order_by(FAQ.id.desc()).all())

@app.route('/faq/<int:fid>/delete',methods=['POST'])
@login_required
def delete_faq(fid): db.session.delete(FAQ.query.get_or_404(fid)); db.session.commit(); flash('FAQ deleted.','success'); return redirect(url_for('faq'))

@app.route('/chat',methods=['POST'])
@login_required
def chat():
    data=request.get_json(silent=True) or request.form
    message=str(data.get('message','')).strip()
    if not message: return jsonify(reply='Please type a question.')
    text=message.lower(); products=Product.query.all()
    # Exact product-name and stock questions
    for p in products:
        if p.name.lower() in text or p.sku.lower() in text:
            if any(w in text for w in ['stock','available','quantity','left','have']):
                return jsonify(reply=f'{p.name}: {p.stock} units currently available. Price: {money(p.price)}.' )
            return jsonify(reply=f'{p.name} is listed under {p.category}. Price: {money(p.price)}. Stock: {p.stock} units.')
    if any(w in text for w in ['all products','catalogue','catalog','what do you sell','list products']):
        return jsonify(reply='Current catalogue: '+'; '.join(f'{p.name} ({p.stock} in stock, {money(p.price)})' for p in products))
    if any(w in text for w in ['low stock','running out','reorder']):
        low=[p for p in products if p.stock<=p.low_stock_at]
        return jsonify(reply=('Low-stock items: '+', '.join(f'{p.name} ({p.stock})' for p in low)) if low else 'Great! No products are currently below their stock threshold.')
    best=None; best_score=0
    words=set(w for w in text.split() if len(w)>2)
    for f in FAQ.query.all():
        hay=(f.question+' '+f.keywords).lower(); score=len(words & set(hay.replace(',',' ').split()))
        if score>best_score: best,best_score=f,score
    if best and best_score: return jsonify(reply=best.answer)
    return jsonify(reply=f"I'm {business_name()}'s assistant. I can answer product, price, stock, opening-hours, payment and return questions. Try asking: 'Is USB Cable available?' or 'Show low stock items'.")

@app.route('/reports')
@login_required
def reports():
    sales_all=Sale.query.order_by(Sale.created_at.desc()).all()
    total=sum(s.total for s in sales_all); units=sum(s.quantity for s in sales_all)
    by_product={}
    for s in sales_all:
        by_product.setdefault(s.product_name,{'qty':0,'revenue':0})
        by_product[s.product_name]['qty']+=s.quantity; by_product[s.product_name]['revenue']+=s.total
    return render_template('reports.html', total=total, units=units, count=len(sales_all), by_product=by_product, sales=sales_all[:20])

@app.route('/reports/export')
@login_required
def export_sales():
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(['Sale ID','Date','Product','Quantity','Unit Price','Total','Customer'])
    for s in Sale.query.order_by(Sale.created_at.desc()).all(): writer.writerow([s.id,s.created_at.strftime('%Y-%m-%d %H:%M'),s.product_name,s.quantity,s.unit_price,s.total,s.customer])
    return Response('\ufeff'+output.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=smartbiz-sales.csv'})

@app.route('/settings',methods=['GET','POST'])
@login_required
def settings():
    if request.method=='POST':
        name=request.form.get('business_name','').strip(); typ=request.form.get('business_type','Retail').strip()
        if name:
            for key,val in [('business_name',name),('business_type',typ)]:
                obj=db.session.get(Setting,key)
                if obj: obj.value=val
                else: db.session.add(Setting(key=key,value=val))
            db.session.commit(); flash('Business profile saved.','success')
        else: flash('Business name cannot be empty.','error')
        return redirect(url_for('settings'))
    return render_template('settings.html', business_type=setting('business_type','Retail'))

@app.errorhandler(404)
def not_found(e): return render_template('error.html',code=404,message='Page not found'),404

with app.app_context():
    db.create_all(); seed_data()

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT',5000)),debug=False)
