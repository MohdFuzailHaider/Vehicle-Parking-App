from flask import Flask, render_template, request, url_for, flash, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime
import math

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Getting absolute path for database file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(BASE_DIR, "parking.db")

# Database
def init_db():
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # USER TABLE
    cur.execute('''
    CREATE TABLE IF NOT EXISTS Users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Username TEXT NOT NULL UNIQUE,
        Password TEXT NOT NULL,
        Contact TEXT NOT NULL UNIQUE,
        First_name TEXT NOT NULL,
        Last_name TEXT NOT NULL
    )
    ''')

    # PARKING LOT TABLE
    cur.execute('''
    CREATE TABLE IF NOT EXISTS Parking_Lots(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Prime_location_name TEXT NOT NULL,
        Price REAL NOT NULL,
        Address TEXT NOT NULL,
        Pin_Code TEXT NOT NULL,
        Max_spots INTEGER NOT NULL
    )
    ''')

    # PARKING SPOT TABLE
    cur.execute('''
    CREATE TABLE IF NOT EXISTS Parking_Spots(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Lot_id INTEGER,
        Status TEXT CHECK(Status IN ('A','O')) NOT NULL DEFAULT 'A',
        FOREIGN KEY(Lot_id) REFERENCES Parking_Lots(id)
    )
    ''')

    # RESERVE SPOT TABLE
    cur.execute('''
    CREATE TABLE IF NOT EXISTS Reserve_Spots(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Spot_id INTEGER,
        User_id INTEGER,
        Parking_Timestamp DATETIME NOT NULL,
        Leaving_Timestamp DATETIME NOT NULL,
        COST INTEGER NOT NULL,
        FOREIGN KEY(Spot_id) REFERENCES Parking_Spots(id),
        FOREIGN KEY(User_id) REFERENCES Users(id)
    )
    ''')

    # ADMIN TABLE
    cur.execute('''
    CREATE TABLE IF NOT EXISTS Admin(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Admin_name TEXT UNIQUE NOT NULL,
        Password TEXT NOT NULL,
        First_name TEXT NOT NULL,
        Last_name TEXT NOT NULL,
        Contact TEXT NOT NULL UNIQUE
        )
    ''')
    

# Routes
@app.route('/')
def home_page():
    return render_template('home.html')


#login page
@app.route('/user_login', methods=["GET", "POST"])
def user_login():
    if request.method == "POST":
        username = request.form['username']
        password = request.form['password']

        if not username or not password:
            flash("Both fields are required", "warning")
            return redirect(url_for("user_login"))

        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        cur.execute("SELECT * FROM Users WHERE Username=?", (username,))
        user = cur.fetchone()
        cur.execute("SELECT * FROM Admin WHERE Admin_name=?", (username,))
        admin = cur.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):  # user[2] is Password
            session['user_id'] = user[0]
            session['username'] = user[1]
            flash('Login Successful', 'success')
            return redirect(url_for('user_dashboard'))
        
        elif admin and check_password_hash(admin[2], password):
            session['admin_id'] = admin[0]
            session['admin_name'] = admin[1]
            flash('Login Successful', 'success')
            return redirect(url_for('admin'))

        else:
            flash('Invalid Username or Password', 'danger')
            return redirect(url_for('user_login'))

    return render_template('user_login.html')


#register page
@app.route('/register_user', methods=["GET", "POST"])
def User_registration():
    if request.method == "POST":
        username = request.form.get('username')
        password = request.form.get('password')
        contact = request.form.get('contact')
        first_name = request.form.get('f_name')
        last_name = request.form.get('l_name')

        if not contact or not contact.isdigit() or len(contact) != 10:
            flash("Contact must be a 10-digit number", "danger")
            return redirect(url_for("User_registration"))

        if not all([username, password, contact, first_name, last_name]):
            flash("All fields are required", "warning")
            return redirect(url_for("User_registration"))

        hashed_password = generate_password_hash(password)

        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO Users (Username, Password, Contact, First_name, Last_name)
                VALUES (?, ?, ?, ?, ?)
            ''', (username, hashed_password, contact, first_name, last_name))
            conn.commit()
            conn.close()
            flash("Registration successful. You can now log in.", "success")
            return redirect(url_for("user_login"))
        except sqlite3.IntegrityError:
            flash("Username or contact already exists", "danger")
            return redirect(url_for("User_registration"))

    return render_template('register.html')


#user homepage/dashboard
@app.route("/user_dashboard", methods=['GET'])
def user_dashboard():
    if 'user_id' not in session:
        flash("Please log in to view the dashboard", "warning")
        return redirect(url_for('user_login'))

    user_id = session['user_id']

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # username fectching for displaying in dashboard greeting
    cur.execute("SELECT Username FROM Users WHERE id = ?", (user_id,))
    username = cur.fetchone()[0]



    cur.execute('''
        SELECT RS.Spot_id, PL.Prime_location_name, RS.Parking_Timestamp, RS.Leaving_Timestamp, RS.COST, RS.Vehicle_no, PS.Status
        FROM Reserve_Spots RS
        JOIN Parking_Spots PS ON RS.Spot_id = PS.id
        JOIN Parking_Lots PL ON PS.Lot_id = PL.id
        WHERE RS.User_id = ?
    ''', (user_id,))
    bookings = cur.fetchall()

    search_by = request.args.get('search_by')
    search_value = request.args.get('search_value')

    query = "SELECT id, Prime_location_name, Max_spots FROM Parking_Lots"
    params= []

    lot_data = []

    if search_by and search_value:
        if search_by == 'city': 
            query += " WHERE Address = ?"
            params.append(search_value)
        elif search_by == 'pin_code':
            query += " WHERE Pin_code LIKE ? "
            params.append(f"%{search_value}%")
        
        cur.execute(query,params)
        lots= cur.fetchall()

        for lot_id, name, max_spots in lots:
            cur.execute("SELECT COUNT(*) FROM Parking_Spots WHERE Lot_id = ? AND Status == 'A'", (lot_id,))
            available= cur.fetchone()[0]

            lot_data.append({
                'id': lot_id,
                'address': name,
                'available': available
            })

    conn.close()

    return render_template('user_dashboard.html', username= username, bookings=bookings, lot_data = lot_data)

@app.route("/user_spot_booking/<int:lot_id>", methods=['GET', 'POST'])
def user_spot_booking(lot_id):
    if 'user_id' not in session:
        flash("Please log in first", "warning")
        return redirect(url_for('user_login'))
    
    user_id = session['user_id']

    conn= sqlite3.connect(db_path)
    cur= conn.cursor()


    if request.method=='POST':
        lot_id= request.form.get('lot_id')
        spot_id= request.form.get('spot_id')
        vehicle_no = request.form.get('vehicle_no')
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur.execute('''
            SELECT Price
            FROM Parking_Lots
            WHERE id = ?''', 
            (lot_id,))
        
        cost= cur.fetchone()[0]


        cur.execute('''
            UPDATE Parking_Spots
            SET Status = 'O' 
            WHERE id= ?''',
            (spot_id,))
        
        cur.execute('''
            INSERT INTO Reserve_Spots
            (Spot_id, User_id, Parking_Timestamp, COST, Vehicle_no)
            Values (?,?,?,?,?)
            ''', (spot_id,user_id, timestamp, cost, vehicle_no))
        
        conn.commit()
        conn.close()

        flash('Spot booked successfully!!', 'success')
        return redirect(url_for('user_dashboard'))



    else:    

        cur.execute('''
            SELECT id 
            FROM Parking_Spots
            WHERE Lot_id = ? AND Status= 'A'
            ORDER BY id 
            LIMIT 1''',
            (lot_id,))
    
        row= cur.fetchone()
    
        spot_id= row[0]

        conn.close()

        return render_template("user_spot_booking.html", lot_id= lot_id, user_id = user_id, spot_id= spot_id)


@app.route("/user_spot_release/<int:spot_id>", methods=['GET', 'POST'])
def user_spot_release(spot_id):
    if 'user_id' not in session:
        flash('Please to release spot', 'warning')
        return redirect(url_for('user_login'))
    
    user_id = session['user_id']
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    if request.method == 'POST':
        vehicle_no = request.form .get('vehicle_no')
        parking_time = request.form.get('parking_time')
        leaving_time = datetime.now()
        cost = float(request.form.get('cost'))

        parking_time_breakup = datetime.strptime(parking_time, "%Y-%m-%d %H:%M:%S")
        duration = (leaving_time - parking_time_breakup).total_seconds() /3600
        hours = math.ceil(duration)
        total_cost = round(cost * hours, 2)

        cur.execute('''
            UPDATE Reserve_Spots
            SET Leaving_Timestamp = ?, COST = ?
            WHERE Spot_id= ?''',
            (leaving_time.strftime("%Y-%m-%d %H:%M:%S"), total_cost, spot_id))

        cur.execute('''
            UPDATE Parking_Spots
            SET Status = 'A'
            WHERE id = ? ''',
            (spot_id,))

        conn.commit()
        conn.close()

        flash(f'Spot released successfully!! Total Cost: ₹{total_cost}', 'success')
        return redirect(url_for('user_dashboard'))        

    else:

        cur.execute('''
            SELECT Parking_Timestamp, Vehicle_no, COST
            FROM Reserve_Spots
            WHERE Spot_id = ? AND Leaving_Timestamp IS NULL''', 
            (spot_id,))
        
        result = cur.fetchone()

        leaving_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return render_template("user_spot_release.html", spot_id = spot_id, parking_timestamp = result[0], vehicle_no = result[1], cost = result[2], leaving_time= leaving_time)

# ROUTE AFTER USER LOGIN
@app.route('/user_summary')
def user_summary():
    if 'user_id' not in session:
        flash('Please login to see your summary', 'warning')
        return redirect(url_for('user_login'))
    
    user_id = session['user_id']

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute('''
        SELECT COUNT(*) 
        FROM Reserve_Spots
        WHERE User_id= ?''',
        (user_id,))
    total = cur.fetchone()[0]
    
    cur.execute('''
        SELECT COUNT(User_id) 
        FROM Reserve_Spots
        WHERE User_id= ? AND Leaving_Timestamp IS NULL
        ''',
        (user_id,))
    
    occupied = cur.fetchone()[0]
    
    vacant = total - occupied

    conn.close()

    return render_template("user_summary.html", total = total, occupied = occupied, vacant = vacant)

@app.route('/user_edit_profile', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session:
        flash("Please Login to access profile edit", "warning")
        return render_template("user_login.html")
    
    user_id = session["user_id"]
    conn= sqlite3.connect(db_path)
    cur = conn.cursor()

    if request.method=='POST':
        #taking all new info via form
        username= request.form['username']
        contact= request.form['contact']
        f_name = request.form['f_name']
        l_name = request.form['l_name']
        current_pass = request.form['current_password']
        new_pass = request.form['new_password']
        new_pass_con= request.form['confirm_new_password']

        #calling pass from database
        cur.execute("SELECT Password FROM Users WHERE id = ?", (user_id,))
        actual_pass = cur.fetchone()[0]

        if not check_password_hash(actual_pass, current_pass):
            flash("Incorrect Password", "danger")
            return redirect(url_for('edit_profile'))
        
        if new_pass:
            if new_pass != new_pass_con:
                conn.close()
                flash("New passwords do not match", "danger")
                return redirect(url_for('edit_profile'))
            pass_to_save = generate_password_hash(new_pass)

        else:
            pass_to_save = generate_password_hash(current_pass)

        #Updating the profile
        cur.execute('''
            UPDATE Users SET Username=?, Password=?, Contact=?, First_name=?, Last_name=? WHERE id= ?''', (username, pass_to_save, contact ,f_name, l_name, user_id))
        conn.commit()
        conn.close()
        flash("Profile Updated Suscessfully", "success")
        return redirect(url_for('edit_profile'))

    cur.execute("SELECT Username, Contact, First_name, Last_name FROM Users WHERE id = ?", (user_id,))
    row= cur.fetchone()
    conn.close()

    return render_template('user_edit_profile.html', username=row[0], contact=row[1], First_name= row[2], Last_name=row[3])

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for("user_login"))



# admin homepage
@app.route('/admin')
def admin():
    if 'admin_id' not in session:
        flash("Please log in to view the dashboard", "warning")
        return redirect(url_for('user_login'))

    admin_id = session['admin_id']

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # username fectching for displaying in dashboard greeting
    cur.execute("SELECT Admin_name FROM Admin WHERE id = ?", (admin_id,))
    admin = cur.fetchone()[0]
    

    cur.execute("SELECT id, Prime_location_name, Max_spots FROM Parking_Lots")
    lots = cur.fetchall()

    lot_data= []
    try:
        for lot_id, name, _ in lots:
            cur.execute("SELECT id, Status FROM Parking_Spots WHERE Lot_id = ?", (lot_id,))
            statuses = cur.fetchall()

            total = len(statuses)
            occupied = sum(1 for s in statuses if s[1] == 'O')
            vacant = total - occupied

            spots = [{'id': s[0], 'status': s[1]} for s in statuses]

            lot_data.append({
            'id': lot_id,
            'name': name,
            'total': total,
            'occupied': occupied,
            'vacant': vacant,
            'spots': spots
            })

    finally:
        conn.close()
    
    return render_template('admin.html', admin= admin, lots = lot_data)

# admin homepage pe specific lot edit ka page route
@app.route('/admin_lot_edit/<int:lot_id>', methods=['GET', 'POST'])
def admin_lot_edit(lot_id):
    if 'admin_id' not in session:
        flash('Please Login to access profile edit', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Sync Parking_Spots count
    cur.execute("SELECT COUNT(*) FROM Parking_Spots WHERE lot_id = ?", (lot_id,))
    current_spots = cur.fetchone()[0]

    if request.method == 'POST':
        location = request.form['location']
        address = request.form['address']
        pincode = request.form['pincode']
        price = request.form['price']
        max_spots = int(request.form['max_spots'])
        current_pass = request.form['current_password']

        cur.execute('SELECT Password FROM Admin WHERE id = ?', (admin_id,))
        actual_pass = cur.fetchone()[0]

        if not check_password_hash(actual_pass, current_pass):
            flash('Incorrect Password', 'danger')
            return redirect(url_for('admin_lot_edit', lot_id=lot_id))

        # Update Parking_Lots table
        cur.execute('''
            UPDATE Parking_Lots
            SET Prime_location_name = ?, Price = ?, Address = ?, Pin_Code = ?, Max_spots = ? 
            WHERE id = ?
        ''', (location, price, address, pincode, max_spots, lot_id))
        
        

        if max_spots < current_spots:
            to_remove = current_spots - max_spots
            cur.execute('''
                DELETE FROM Parking_Spots 
                WHERE id IN (
                    SELECT id FROM Parking_Spots 
                    WHERE Lot_id = ? AND Status = 'A'
                    LIMIT ?
                )
            ''', (lot_id, to_remove))

        elif max_spots > current_spots:
            to_add = max_spots - current_spots
            for _ in range(to_add):
                cur.execute('INSERT INTO Parking_Spots (lot_id, Status) VALUES (?, "A")', (lot_id,))
        
        conn.commit()
        flash('Lot Updated successfully', 'success')

    cur.execute("SELECT Prime_location_name, Price, Address, Pin_code, Max_spots FROM Parking_lots WHERE id = ?", (lot_id,))
    row = cur.fetchone()
    conn.close()

    return render_template('admin_lot_edit.html', lot_id=lot_id, location=row[0], price=row[1], address=row[2], pincode=row[3], max_spots=row[4])

# route for deleting that specific lot
@app.route('/admin_delete_lot/<int:lot_id>', methods= ['POST'])
def admin_delete_lot(lot_id):
    if 'admin_id' not in session:
        flash('Please Login to access profile edit', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Delete all parking spots associated with the lot first
    cur.execute("DELETE FROM Parking_Spots WHERE Lot_id = ?", (lot_id,))
        
    # Then delete the parking lot itself
    cur.execute("DELETE FROM Parking_Lots WHERE id = ?", (lot_id,))
        
    conn.commit()
    flash("Parking lot deleted successfully", "success")
    conn.close()
    return redirect(url_for('admin'))



# admin homepage pe specific lot ka specific spot ka page route
@app.route('/admin_spot_view/<int:spot_id>')
def admin_spot_view(spot_id):
    if 'admin_id' not in session:
        flash('Please Login to access spot view', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    #status fetching admin_spot_view pe status show krne ke liye
    cur.execute('''
        SELECT Status
        FROM Parking_Spots
        WHERE id= ?''',
        (spot_id,))
    status = cur.fetchone()[0]


    return render_template('admin_spot_view.html', id=spot_id, status =status)

@app.route('/admin_spot_detail/<int:spot_id>')
def admin_spot_detail(spot_id):
    if 'admin_id' not in session:
        flash('Please login to access Spot Detail', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute('''
        SELECT * 
        FROM Reserve_Spots
        WHERE Spot_id = ?''', (spot_id,))
    result = cur.fetchone()
    
    return render_template('admin_spot_detail.html', id= spot_id, User_id= result[2], Vehicle_no = result[6], time= result[3], cost= result[5] )

# jo spot open kiya usko delete krne ka route
@app.route('/admin_delete_spot/<int:spot_id>',  methods = ['POST'])
def admin_delete_spot(spot_id):
    if 'admin_id' not in session:
        flash('Please Login to access spot view', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute('''
        SELECT Lot_id 
        FROM Parking_Spots
        WHERE id = ?''',
        (spot_id,))
    
    lot_id = cur.fetchone()[0]

    cur.execute('''
        DELETE
        FROM Parking_Spots
        WHERE id = ?''',
        (spot_id,))
    
    cur.execute('''
        SELECT COUNT(*)
        FROM Parking_Spots
        WHERE Lot_id = ?''',
        (lot_id,))
    
    max_spots = cur.fetchone()[0]

    cur.execute('''
        UPDATE Parking_Lots
        SET Max_spots = ?
        WHERE id = ?''',
        (max_spots, lot_id))
        
    conn.commit()
    flash('Spot deleted successfully', 'success')
    conn.close()
    return redirect(url_for('admin'))



#route to add more lots
@app.route('/admin_add_lot', methods=['GET', 'POST'])
def admin_add_lot():
    if 'admin_id' not in session:
        flash('Please Login to access add lot', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    
    if request.method == 'POST':
        location = request.form['location']
        address = request.form['address']
        pincode = request.form['pincode']
        price = request.form['price']
        max_spots = request.form['max_spots']
        current_pass = request.form['current_password']

        cur.execute('''
        SELECT Password
        FROM Admin
        Where ID = ?''',
        (admin_id,))
        actual_pass = cur.fetchone()[0]

        if not all([location, address, pincode, price, max_spots]):
            flash("All fields are required", "danger")
            return redirect(url_for("admin_add_lot"))


        if not check_password_hash(actual_pass, current_pass):
            flash('Incorrect Password', 'danger')
            return redirect(url_for('admin_add_lot'))
        

        
        cur.execute('''
            INSERT INTO Parking_Lots 
            (Prime_location_name, Price, Address, Pin_code, Max_spots)
            VALUES (?,?,?,?,?)''',
            (location, price, address, pincode, max_spots)
        )

        lot_id = cur.lastrowid

        to_add = int(max_spots)
        for _ in range(to_add):
            cur.execute('INSERT INTO Parking_Spots (Lot_id, Status) VALUES (?, "A")', (lot_id,))
            
        conn.commit()
        flash('Lot Added Successfully', 'success')

        conn.close()



    
    return render_template('admin_add_lot.html')



@app.route('/admin_user')
def admin_user():
    if 'admin_id' not in session:
        flash('Please Login to access profile edit', 'warning')
        return render_template('user_login.html')
    
    admin_id = session['admin_id']

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute('''
        SELECT id, Username,  Contact, First_name, Last_name
        FROM Users''')
    
    result= cur.fetchall()
    conn.close()

    return render_template('admin_user.html', users= result)

@app.route('/admin_search', methods=['GET'])
def admin_search():
    if 'admin_id' not in session:
        flash('Please Login to access profile edit', 'warning')
        return render_template('user_login.html')
    
    search_by = request.args.get('search_by')
    search_value = request.args.get('search_value')

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    query= "SELECT id, Prime_location_name, Max_spots FROM Parking_Lots"
    params= []

    lot_data= []

    if search_by and search_value:
        if search_by == 'lot_id':
            query += " WHERE id = ?"
            params.append(search_value)
        elif search_by == 'pin_code':
            query += " WHERE Pin_Code LIKE ? "
            params.append(f"%{search_value}%")

        cur.execute(query, params)        
        lots = cur.fetchall()

        
        try:
            for lot_id, name, _ in lots:
                cur.execute("SELECT id, Status FROM Parking_Spots WHERE Lot_id = ?", (lot_id,))
                statuses = cur.fetchall()

                total = len(statuses)
                occupied = sum(1 for s in statuses if s[1] == 'O')
                vacant = total - occupied

                spots = [{'id': s[0], 'status': s[1]} for s in statuses]

                lot_data.append({
                'id': lot_id,
                'name': name,
                'total': total,
                'occupied': occupied,
                'vacant': vacant,
                'spots': spots
                })

        finally:
            conn.close()
    else:
        conn.close()

    return render_template('admin_search.html', lots= lot_data)

@app.route('/admin_summary')
def admin_summary():
    if 'admin_id' not in session:
        flash('Please Login to access admin summary', 'warning')
        return render_template('user_login.html')
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    #code from making Spots graph
    cur.execute('SELECT id FROM Parking_Lots')
    rows = cur.fetchall()

    lots_id = [row[0] for row in rows]

    total= 0
    occupied= 0

    for lot_id in lots_id:
        cur.execute('SELECT Status FROM Parking_Spots WHERE Lot_id = ?', (lot_id,))
        status= [row[0] for row in cur.fetchall()]
        total += len(status)
        occupied += sum(1 for s in status if s== 'O')

    vacant = total - occupied


    # code for revenue graph
    cur.execute('''
        SELECT pl.id, SUM(rs.COST), pl.Prime_location_name
        FROM Parking_Lots pl
        JOIN Parking_Spots ps ON pl.id = ps.Lot_id
        JOIN Reserve_Spots rs ON ps.id = rs.Spot_id
        WHERE rs.Leaving_Timestamp IS NOT NULL
        GROUP BY pl.id
    ''')
    
    revenue_data = cur.fetchall()
    revenue_lot_name = [row[2] for row in revenue_data]
    revenue_lot = [row[1] for row in revenue_data]

    conn.close()     

    return render_template('admin_summary.html', total = total, vacant= vacant, occupied= occupied, revenue_lot_name=revenue_lot_name, revenue_lot=revenue_lot)

@app.route('/admin_edit', methods = ['GET', 'POST'])
def admin_edit():
    if 'admin_id' not in session:
        flash('Please Login to access profile edit', 'warning')
        return render_template('user_login.html')

    admin_id =session['admin_id']
    conn= sqlite3.connect(db_path)
    cur = conn.cursor()

    if request.method=='POST':
        admin_name =  request.form['username']
        first_name = request.form['f_name']
        last_name = request.form['l_name']
        contact = request.form['contact']
        current_pass = request.form['actual_pass']
        new_pass = request.form['new_pass']
        new_pass_con =request.form['new_pass_con']

        cur.execute("Select Password FROM Admin WHERE id = ?", (admin_id,))
        actual_pass = cur.fetchone()[0]

        if not check_password_hash(actual_pass, current_pass):
            flash('Incorrect Password', 'warning')
            return redirect(url_for('admin_edit'))
        
        if new_pass:
            if new_pass != new_pass_con:
                conn.close()
                flash('New Password do not match!', 'danger')
                return redirect(url_for('admin_edit'))
            pass_to_save = generate_password_hash(new_pass)

        else:
            pass_to_save = generate_password_hash(current_pass)

        cur.execute('''
        UPDATE Admin SET Admin_name = ?, Password = ?, First_name= ?, Last_name = ?, Contact = ?''', (admin_name, pass_to_save, first_name, last_name, contact))
        conn.commit()
        conn.close()

        flash('Profile edited successfully', 'success')
        return redirect(url_for('admin_edit'))


    cur.execute("SELECT Admin_name, First_name, Last_name, Contact FROM Admin WHERE id =?", (admin_id,))
    row = cur.fetchone()
    conn.close()

    return render_template('admin_edit.html', username= row[0], first_name= row[1], last_name = row[2], contact = row[3])

@app.route('/admin_logout')
def admin_logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for("user_login"))

# Main
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
