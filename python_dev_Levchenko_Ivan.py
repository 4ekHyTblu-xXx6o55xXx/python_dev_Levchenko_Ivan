import sqlite3
import datetime
from flask import Flask, request, jsonify

app = Flask(__name__)

def init_db1():
    conn = sqlite3.connect('db1.sqlite')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        login TEXT NOT NULL UNIQUE
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS blog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        FOREIGN KEY (owner_id) REFERENCES users(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS post (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        header TEXT NOT NULL,
        text TEXT NOT NULL,
        author_id INTEGER NOT NULL,
        blog_id INTEGER NOT NULL,
        FOREIGN KEY (author_id) REFERENCES users(id),
        FOREIGN KEY (blog_id) REFERENCES blog(id)
    )''')
    users = [(1, 'alice@mail.com', 'alice'), (2, 'bob@mail.com', 'bob')]
    c.executemany("INSERT OR IGNORE INTO users (id, email, login) VALUES (?, ?, ?)", users)
    blogs = [(1, 1, 'Блог Алисы', 'Про путешествия')]
    c.executemany("INSERT OR IGNORE INTO blog (id, owner_id, name, description) VALUES (?, ?, ?, ?)", blogs)
    posts = [(1, 'Пост', 'Текст', 1, 1)]
    c.executemany("INSERT OR IGNORE INTO post (id, header, text, author_id, blog_id) VALUES (?, ?, ?, ?, ?)", posts)
    conn.commit()
    conn.close()

def init_db2():
    conn = sqlite3.connect('db2.sqlite')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS space_type (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS event_type (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        datetime TEXT,
        user_id INTEGER,
        space_type_id INTEGER,
        event_type_id INTEGER,
        post_id INTEGER,
        FOREIGN KEY (space_type_id) REFERENCES space_type(id),
        FOREIGN KEY (event_type_id) REFERENCES event_type(id)
    )''')
    spaces = [(1, 'global'), (2, 'blog'), (3, 'post')]
    c.executemany("INSERT OR IGNORE INTO space_type (id, name) VALUES (?, ?)", spaces)
    events = [(1, 'login'), (2, 'comment'), (3, 'create_post'), (4, 'delete_post'), (5, 'logout')]
    c.executemany("INSERT OR IGNORE INTO event_type (id, name) VALUES (?, ?)", events)
    now = datetime.datetime.now()
    logs = [(1, now.isoformat(), 1, 1, 1, None)]
    c.executemany("INSERT INTO logs (id, datetime, user_id, space_type_id, event_type_id, post_id) VALUES (?, ?, ?, ?, ?, ?)", logs)
    conn.commit()
    conn.close()

init_db1()
init_db2()


@app.route('/api/comments', methods=['GET'])
def get_comments():
    login = request.args.get('login')
    if not login:
        return jsonify({"error": "no login"}), 400

    conn1 = sqlite3.connect('db1.sqlite')
    c1 = conn1.cursor()
    c1.execute("SELECT id FROM users WHERE login = ?", (login,))
    row = c1.fetchone()
    if not row:
        return jsonify({"error": "user not found"}), 404
    user_id = row[0]
    conn1.close()

    conn2 = sqlite3.connect('db2.sqlite')
    c2 = conn2.cursor()
    c2.execute('''
        SELECT post_id, COUNT(*) FROM logs
        WHERE user_id = ? AND event_type_id = 2   -- 2 = comment
        GROUP BY post_id
    ''', (user_id,))
    rows = c2.fetchall()
    conn2.close()

    result = []
    for post_id, cnt in rows:
        conn1 = sqlite3.connect('db1.sqlite')
        c1 = conn1.cursor()
        c1.execute('''
            SELECT p.header, u.login
            FROM post p, users u
            WHERE p.id = ? AND p.author_id = u.id
        ''', (post_id,))
        post_info = c1.fetchone()
        conn1.close()
        if post_info:
            result.append({
                "login": login,
                "post_header": post_info[0],
                "author_login": post_info[1],
                "comments_count": cnt
            })
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
