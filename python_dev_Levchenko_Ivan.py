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
# Добавляю данные только если таблица users пуста
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        users = [(1, 'alice@mail.com', 'alice'), (2, 'bob@mail.com', 'bob'), (3, 'charlie@mail.com', 'charlie')]
        c.executemany("INSERT INTO users (id, email, login) VALUES (?, ?, ?)", users)
        blogs = [(1, 1, 'Блог Алисы', 'Про путешествия'), (2, 2, 'Блог Боба', 'Про технологии')]
        c.executemany("INSERT INTO blog (id, owner_id, name, description) VALUES (?, ?, ?, ?)", blogs)
        posts = [(1, 'Мой первый пост', 'Текст...', 1, 1), (2, 'Как программировать', 'Много букв', 2, 2)]
        c.executemany("INSERT INTO post (id, header, text, author_id, blog_id) VALUES (?, ?, ?, ?, ?)", posts)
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
# Справочники
    c.execute("SELECT COUNT(*) FROM space_type")
    if c.fetchone()[0] == 0:
        spaces = [(1, 'global'), (2, 'blog'), (3, 'post')]
        c.executemany("INSERT INTO space_type (id, name) VALUES (?, ?)", spaces)
    c.execute("SELECT COUNT(*) FROM event_type")
    if c.fetchone()[0] == 0:
        events = [(1, 'login'), (2, 'comment'), (3, 'create_post'), (4, 'delete_post'), (5, 'logout')]
        c.executemany("INSERT INTO event_type (id, name) VALUES (?, ?)", events)

    c.execute("SELECT COUNT(*) FROM logs")
    if c.fetchone()[0] == 0:
        now = datetime.datetime.now()
        day1 = now - datetime.timedelta(days=2)
        day2 = now - datetime.timedelta(days=1)
        logs = [
            (1, day1.isoformat(), 1, 1, 1, None),  # login
            (2, day1.isoformat(), 1, 3, 2, 1),     # comment
            (3, day1.isoformat(), 1, 2, 3, None),  # create_post
            (4, day1.isoformat(), 1, 1, 5, None),  # logout
            (5, day2.isoformat(), 2, 1, 1, None),  # login
            (6, day2.isoformat(), 2, 3, 2, 2),     # comment
            (7, day2.isoformat(), 2, 1, 5, None),  # logout
        ]
        c.executemany("INSERT INTO logs (id, datetime, user_id, space_type_id, event_type_id, post_id) VALUES (?, ?, ?, ?, ?, ?)", logs)
    conn.commit()
    conn.close()

init_db1()
init_db2()

def get_user_id(login):
    conn = sqlite3.connect('db1.sqlite')
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE login = ?", (login,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

@app.route('/api/comments', methods=['GET'])
def get_comments():
    login = request.args.get('login')
    if not login:
        return jsonify({"error": "Missing login"}), 400
    user_id = get_user_id(login)
    if user_id is None:
        return jsonify({"error": "User not found"}), 404

    conn = sqlite3.connect('db2.sqlite')
    conn.execute("ATTACH DATABASE 'db1.sqlite' AS db1")
    c = conn.cursor()
    c.execute('''
        SELECT p.header, u.login, COUNT(*) as cnt
        FROM logs l
        JOIN db1.post p ON l.post_id = p.id
        JOIN db1.users u ON p.author_id = u.id
        WHERE l.user_id = ? AND l.event_type_id = 2   -- 2 = comment
        GROUP BY l.post_id
    ''', (user_id,))
    rows = c.fetchall()
    conn.close()

    result = [{"login": login, "post_header": r[0], "author_login": r[1], "comments_count": r[2]} for r in rows]
    return jsonify(result)

@app.route('/api/general', methods=['GET'])
def get_general():
    login = request.args.get('login')
    if not login:
        return jsonify({"error": "Missing login"}), 400
    user_id = get_user_id(login)
    if user_id is None:
        return jsonify({"error": "User not found"}), 404

    conn = sqlite3.connect('db2.sqlite')
    c = conn.cursor()
# Группировка по датам
    c.execute('''
        SELECT
            date(datetime) as dt,
            SUM(CASE WHEN event_type_id = 1 THEN 1 ELSE 0 END) as logins,
            SUM(CASE WHEN event_type_id = 5 THEN 1 ELSE 0 END) as logouts,
            SUM(CASE WHEN space_type_id = 2 THEN 1 ELSE 0 END) as blog_actions
        FROM logs
        WHERE user_id = ?
        GROUP BY dt
    ''', (user_id,))
    rows = c.fetchall()
    conn.close()

    result = [{"date": r[0], "logins": r[1], "logouts": r[2], "blog_actions": r[3]} for r in rows]
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5000)