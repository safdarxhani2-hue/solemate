from werkzeug.security import generate_password_hash, check_password_hash

from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from urllib.parse import urlparse, urljoin



app = Flask(__name__)
app.secret_key = 'supersecretkey'
failed_logins = {}
DB_PATH = 'db.sqlite3'


def is_admin():
    """
    Returns True if the currently logged-in user is an admin.
    Relies on the session['is_admin'] flag set at login.
    """
    return session.get('is_admin', 0) == 1


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # ✅ important
    return conn

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Users table
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0
    )
    """)

    # Products table
    c.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        color TEXT,
        size TEXT,
        price REAL,
        image_url TEXT
    )
    """)

    # Cart table
    c.execute("""
    CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT,
        product_id INTEGER,
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    """)

    # Wishlist table
    c.execute("""
    CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    """)

    # Orders table
    c.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT,
        product_id INTEGER,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    """)

    # Add dummy products if table is empty
    c.execute("SELECT COUNT(*) as count FROM products")
    if c.fetchone()[0] == 0:  # ✅ use tuple index 0
        dummy_data = [
            ("Nike Air Zoom", "Black", "9", 120, "shoe1.jpg"),
            ("Adidas Ultraboost", "White", "8", 150, "shoe2.jpg"),
            ("Puma Runner", "Blue", "10", 90, "shoe3.jpg"),
            ("Converse Classic", "White", "9", 70, "shoe4.jpg"),
            ("Sketchers Foam", "Black", "8", 85, "shoe5.jpg"),
            ("Reebok Flex", "Red", "7", 95, "shoe6.jpg"),
            ("New Balance 550", "Gray", "8", 110, "shoe7.jpg"),
            ("Vans Old Skool", "Black", "9", 80, "shoe8.jpg"),
            ("Under Armour Charged", "White", "10", 130, "shoe9.jpg"),
            ("Fila Disruptor", "Pink", "6", 75, "shoe10.jpg"),
        ]
        c.executemany(
            "INSERT INTO products (name, color, size, price, image_url) VALUES (?, ?, ?, ?, ?)",
            dummy_data
        )
        conn.commit()
        print("✅ Dummy products added")

    conn.commit()
    conn.close()
    print("✅ Database initialized")



   


@app.route('/')
def index():
    return redirect(url_for('dashboard'))



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        # Hash the password
        hashed_password = generate_password_hash(password)

        # Open database connection
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()

        # Insert new user with default name 'User' and non-admin (0)
        c.execute(
            "INSERT INTO users (name, email, password, is_admin) VALUES (?, ?, ?, ?)",
            ('User', email, hashed_password, 0)
        )

        conn.commit()
        conn.close()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')




from urllib.parse import urlparse, urljoin  # ✅ make sure this line is at the top

def is_safe_url(target):
    # Prevent open redirect attacks
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


@app.route('/login', methods=['GET', 'POST'])
def login():
    next_url = request.args.get('next') or request.form.get('next')

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE email=?", (email,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user'] = user['email']
            session['user_id'] = user['id']
            session['is_admin'] = user['is_admin']
            flash('Login successful!', 'success')

            # ✅ redirect safely after login
            if next_url and is_safe_url(next_url):
                return redirect(next_url)

            if session.get('is_admin') == 1:
                return redirect(url_for('admin'))

            return redirect(url_for('dashboard'))

        else:
            flash('Invalid email or password', 'danger')

    # GET or failed POST
    return render_template('login.html', next=next_url)
@app.route('/delete-product/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    if not is_admin():
        flash("Access denied: Admins only", "danger")
        return redirect(url_for('dashboard'))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()

    flash("✅ Product deleted successfully.", "success")
    return redirect(url_for('admin'))


@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    # ✅ Connect to the database first
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Now fetchall() will return dict-like objects
    c = conn.cursor()
    
    if request.method == 'POST':
        color = request.form.get('color')
        size = request.form.get('size')
        price = request.form.get('price')
        query = "SELECT * FROM products WHERE 1=1"
        params = []
        if color:
            query += " AND color = ?"
            params.append(color)
        if size:
            query += " AND size = ?"
            params.append(size)
        if price:
            query += " AND price <= ?"
            params.append(float(price))
        c.execute(query, params)
    else:
        c.execute("SELECT * FROM products")
    
    products = c.fetchall()
    conn.close()
    
    return render_template('dashboard.html', products=products)


@app.route('/add-to-cart/<int:product_id>')
def add_to_cart(product_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO cart (user_email, product_id) VALUES (?, ?)", (session['user'], product_id))
    conn.commit()
    conn.close()
    flash("Added to cart!", "success")
    return redirect(url_for('cart'))
@app.route('/cart')
def cart():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()  # ✅ Use sole mate.db
    c = conn.cursor()

    # Fetch cart items along with product details
    c.execute("""
        SELECT products.id, products.name, products.color, products.size, products.price, products.image_url
        FROM cart
        JOIN products ON cart.product_id = products.id
        WHERE cart.user_email = ?
    """, (session['user'],))

    items = c.fetchall()

    # Calculate total price
    total = sum([item['price'] for item in items])

    conn.close()

    return render_template('cart.html', items=items, total=total)


@app.route('/remove-from-cart/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        DELETE FROM cart 
        WHERE id = (
            SELECT id FROM cart 
            WHERE user_email = ? AND product_id = ? LIMIT 1
        )
    """, (session['user'], product_id))
    conn.commit()
    conn.close()
    flash("Item removed from cart!", "success")
    return redirect(url_for('cart'))

@app.route('/clear-cart', methods=['POST'])
def clear_cart():
    if 'user' not in session:
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM cart WHERE user_email = ?", (session['user'],))
    conn.commit()
    conn.close()
    flash("Cart cleared!", "success")
    return redirect(url_for('cart'))

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if not is_admin():
        flash("Access denied: Admins only", "danger")
        return redirect(url_for('dashboard'))
    # ... rest of admin code


    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if request.method == 'POST':
        name = request.form['name']
        color = request.form['color']
        size = request.form['size']
        price = request.form['price']
        image_url = request.form['image_url']
       
        

        c.execute("""
            INSERT INTO products (name, color, size, price, image_url)
            VALUES (?, ?, ?, ?, ?)
        """, (name, color, size, float(price), image_url))

        conn.commit()
        flash("Product added!", "success")

    c.execute("SELECT * FROM products")
    products = c.fetchall()
    conn.close()
    return render_template('admin.html', products=products)

@app.route('/edit-product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    if not is_admin():
        flash("Access denied: Admins only", "danger")
        return redirect(url_for('dashboard'))
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if request.method == 'POST':
        name = request.form['name']
        color = request.form['color']
        size = request.form['size']
        price = request.form['price']
        c.execute("UPDATE products SET name=?, color=?, size=?, price=? WHERE id=?",
                  (name, color, size, float(price), product_id))
        conn.commit()
        conn.close()
        flash("Product updated!", "success")
        return redirect(url_for('admin'))
    c.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    product = c.fetchone()
    conn.close()
    return render_template('edit_product.html', product=product)

@app.route('/add-dummy-products')
def add_dummy_products():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    dummy_data = [
        ("Nike Air Zoom", "Black", "9", 120, "shoe1.jpg"),
        ("Adidas Ultraboost", "White", "8", 150, "shoe2.jpg"),
        ("Puma Runner", "Blue", "10", 90, "shoe3.jpg"),
        ("Converse Classic", "White", "9", 70, "shoe4.jpg"),
        ("Sketchers Foam", "Black", "8", 85, "shoe5.jpg"),
        ("Reebok Flex", "Red", "7", 95, "shoe6.jpg"),
        ("New Balance 550", "Gray", "8", 110, "shoe7.jpg"),
        ("Vans Old Skool", "Black", "9", 80, "shoe8.jpg"),
        ("Under Armour Charged", "White", "10", 130, "shoe9.jpg"),
        ("Fila Disruptor", "Pink", "6", 75, "shoe10.jpg"),
    ]

    # Insert only if table is empty
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        c.executemany(
            "INSERT INTO products (name, color, size, price, image_url) VALUES (?, ?, ?, ?, ?)",
            dummy_data
        )
        conn.commit()
        conn.close()
        return "✅ Dummy products added!"
    else:
        conn.close()
        return "❌ Products already exist."


@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))



# ------------------ Utility Fix for Path ------------------
def clean_image_paths():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE products SET image_url = REPLACE(image_url, '/static/images/', '')")
    conn.commit()
    conn.close()
    print("✅ Cleaned image_url to only filenames.")
@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # ✅ REQUIRED
    c = conn.cursor()

    c.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = c.fetchone()

    c.execute("""
        SELECT products.id,
               products.name,
               products.color,
               products.size,
               products.price,
               products.image_url
        FROM wishlist
        JOIN products ON wishlist.product_id = products.id
        WHERE wishlist.user_id = ?
    """, (user_id,))

    wishlist_items = c.fetchall()
    conn.close()

    return render_template(
        'profile.html',
        user=user,
        wishlist_items=wishlist_items
    )




@app.route('/checkout', methods=['POST'])
def checkout():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Fetch all cart items
    c.execute("SELECT product_id FROM cart WHERE user_email = ?", (session['user'],))
    items = c.fetchall()

    # Insert each item into orders table
    for item in items:
        c.execute("INSERT INTO orders (user_email, product_id) VALUES (?, ?)", (session['user'], item[0]))

    # Clear cart after checkout
    c.execute("DELETE FROM cart WHERE user_email = ?", (session['user'],))
    conn.commit()
    conn.close()

    flash("✅ Checkout successful! Order saved to history.", "success")
    return redirect(url_for('cart'))

@app.route('/order-history')
def order_history():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # ✅ Add this
    c = conn.cursor()
    c.execute("""
        SELECT products.name, products.color, products.size, products.price, orders.timestamp, products.image_url
        FROM orders
        JOIN products ON orders.product_id = products.id
        WHERE orders.user_email = ?
        ORDER BY orders.timestamp DESC
    """, (session['user'],))

    history = c.fetchall()
    conn.close()

    return render_template('order_history.html', history=history)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    product = c.fetchone()
    conn.close()

    if product:
        return render_template('product_detail.html', product=product)
    else:
        flash("Product not found.", "danger")
        return redirect(url_for('dashboard'))
@app.route('/add-to-wishlist/<int:product_id>', methods=['POST'])
def add_to_wishlist(product_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    conn = sqlite3.connect(DB_PATH)         # ✅ correct

    c = conn.cursor()

    # Prevent duplicate wishlist entries
    c.execute("SELECT * FROM wishlist WHERE user_id = ? AND product_id = ?", (user_id, product_id))
    if c.fetchone():
        conn.close()
        return redirect(url_for('profile'))

    c.execute("INSERT INTO wishlist (user_id, product_id) VALUES (?, ?)", (user_id, product_id))
    conn.commit()
    conn.close()
    return redirect(url_for('profile'))


@app.route('/home', methods=['GET'])
def home():
    conn = get_db_connection()
    c = conn.cursor()

    # Optional filters from query params
    color = request.args.get('color')
    size = request.args.get('size')
    max_price = request.args.get('max_price')

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if color:
        query += " AND color = ?"
        params.append(color)
    if size:
        query += " AND size = ?"
        params.append(size)
    if max_price:
        try:
            query += " AND price <= ?"
            params.append(float(max_price))
        except ValueError:
            pass

    c.execute(query, params)
    products = c.fetchall()
    conn.close()

    return render_template('home.html', products=products)






# ------------------ Launch ------------------
if __name__ == '__main__':
    init_db()
   # clean_image_paths()
    app.run(debug=True)