# app.py
from flask import Flask, render_template, request, redirect, url_for, abort, flash, Response
import json
import random
import string
from datetime import datetime, timedelta
import qrcode
import io

# Create the Flask application instance
app = Flask(__name__)
# Set a secret key for flashing messages (required by Flask)
app.secret_key = 'your_super_secret_key_here'

# --- Data Management (The "Database") ---
def load_data():
    """Loads the URL data from data.json."""
    try:
        with open('data.json', 'r') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_data(data):
    """Saves the current URL data to data.json."""
    with open('data.json', 'w') as f:
        json.dump(data, f, indent=4)

def generate_short_code(length=6):
    """Generates a unique, random short code."""
    data = load_data()
    characters = string.ascii_letters + string.digits
    while True:
        short_code = ''.join(random.choices(characters, k=length))
        if short_code not in data:
            return short_code

# --- URL Shortening and Creation ---
@app.route('/', methods=['GET', 'POST'])
def index():
    """
    Handles the main page, displaying the form and creating new short links.
    """
    short_url_to_display = None
    data = load_data()
    
    if request.method == 'POST':
        long_url = request.form.get('long_url')
        password = request.form.get('password')
        custom_code = request.form.get('custom_code')
        expiration_value = request.form.get('expiration_value')
        expiration_unit = request.form.get('expiration_unit')
        
        # Determine the short code to use
        short_code = custom_code if custom_code else generate_short_code()

        # Check if the custom code is already in use
        if custom_code and custom_code in data:
            flash(f"The short code '{custom_code}' is already taken. Please choose another one.", "error")
            return redirect(url_for('index'))
        
        # Calculate expiration time
        expiration_time = None
        if expiration_value and expiration_unit:
            try:
                duration = int(expiration_value)
                if expiration_unit == 'm':
                    expiration_time = (datetime.now() + timedelta(minutes=duration)).isoformat()
                elif expiration_unit == 'h':
                    expiration_time = (datetime.now() + timedelta(hours=duration)).isoformat()
                elif expiration_unit == 'd':
                    expiration_time = (datetime.now() + timedelta(days=duration)).isoformat()
                elif expiration_unit == 'w':
                    expiration_time = (datetime.now() + timedelta(weeks=duration)).isoformat()
            except ValueError:
                # Handle cases where value is not a number
                flash("Invalid expiration value. Please enter a number.", "error")
                return redirect(url_for('index'))

        # Save the new entry
        data[short_code] = {
            'long_url': long_url,
            'password': password,
            'expiration_time': expiration_time,
            'created_at': datetime.now().isoformat(),
            'clicks': 0  # Initialize the click counter
        }
        save_data(data)
        
        short_url_to_display = f"{request.url_root}{short_code}"
    
    # We now pass all links and the datetime object to the template
    return render_template('index.html', short_url=short_url_to_display, all_links=data, datetime=datetime)

# --- URL Redirection and Protection ---
@app.route('/<short_code>', methods=['GET'])
def redirect_to_url(short_code):
    """
    Handles the redirection logic for a short code.
    Checks for expiration, password, and then redirects.
    """
    data = load_data()
    link_info = data.get(short_code)

    if link_info:
        # Check for expiration
        expiration_time_str = link_info.get('expiration_time')
        if expiration_time_str:
            expiration_time = datetime.fromisoformat(expiration_time_str)
            if datetime.now() > expiration_time:
                # Delete the expired link from the data
                del data[short_code]
                save_data(data)
                return render_template('expired.html')
        
        # Check for password
        if link_info.get('password'):
            # This is a protected link, render password form
            return render_template('redirect.html', short_code=short_code)
        
        # Increment the click counter before redirecting
        link_info['clicks'] = link_info.get('clicks', 0) + 1
        save_data(data)
        
        # No password and not expired, redirect immediately
        return redirect(link_info['long_url'])
    
    # If the short code does not exist
    return abort(404)

@app.route('/validate_password/<short_code>', methods=['POST'])
def validate_password(short_code):
    """
    Validates the password submitted for a protected link.
    """
    data = load_data()
    link_info = data.get(short_code)
    
    if link_info:
        submitted_password = request.form.get('submitted_password')
        
        if submitted_password == link_info.get('password'):
            # Passwords match, increment click counter and redirect
            link_info['clicks'] = link_info.get('clicks', 0) + 1
            save_data(data)
            return redirect(link_info['long_url'])
        else:
            # Passwords do not match, re-render form with error message
            flash("Incorrect password", "error")
            return redirect(url_for('redirect_to_url', short_code=short_code))

    return abort(404)

@app.route('/edit/<short_code>', methods=['GET', 'POST'])
def edit_link(short_code):
    """
    Handles editing an existing short link.
    """
    data = load_data()
    link_info = data.get(short_code)
    
    if not link_info:
        abort(404)

    if request.method == 'POST':
        new_password = request.form.get('password')
        expiration_value = request.form.get('expiration_value')
        expiration_unit = request.form.get('expiration_unit')

        # Calculate new expiration time
        new_expiration_time = link_info['expiration_time']
        if expiration_value and expiration_unit:
            try:
                duration = int(expiration_value)
                if expiration_unit == 'm':
                    new_expiration_time = (datetime.now() + timedelta(minutes=duration)).isoformat()
                elif expiration_unit == 'h':
                    new_expiration_time = (datetime.now() + timedelta(hours=duration)).isoformat()
                elif expiration_unit == 'd':
                    new_expiration_time = (datetime.now() + timedelta(days=duration)).isoformat()
                elif expiration_unit == 'w':
                    new_expiration_time = (datetime.now() + timedelta(weeks=duration)).isoformat()
            except ValueError:
                flash("Invalid expiration value. Please enter a number.", "error")
                return redirect(url_for('edit_link', short_code=short_code))
        
        # Update the link's info
        link_info['password'] = new_password
        link_info['expiration_time'] = new_expiration_time
        save_data(data)
        
        flash("Link updated successfully!", "success")
        return redirect(url_for('index'))
    
    return render_template('edit.html', short_code=short_code, link_info=link_info, datetime=datetime)

@app.route('/delete/<short_code>', methods=['POST'])
def delete_link(short_code):
    """
    Deletes a short link from the data.
    """
    data = load_data()
    if short_code in data:
        del data[short_code]
        save_data(data)
        flash(f"Link '{short_code}' has been deleted.", "success")
    return redirect(url_for('index'))

@app.route('/generate_qr/<short_code>')
def generate_qr(short_code):
    """
    Generates and returns a QR code image for a given short URL.
    """
    data = load_data()
    if short_code not in data:
        abort(404)
    
    # Get the full URL from the data
    long_url = request.url_root + short_code
    
    # Generate the QR code image
    img = qrcode.make(long_url)
    
    # Save the image to a byte buffer
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    
    return Response(buf.getvalue(), mimetype='image/png')

@app.route('/details/<short_code>')
def link_details(short_code):
    """
    Displays a details page for a single short link, including the long URL,
    clicks, and QR code.
    """
    data = load_data()
    link_info = data.get(short_code)
    if not link_info:
        abort(404)
    return render_template('details.html', short_code=short_code, link_info=link_info, datetime=datetime, url_root=request.url_root)
