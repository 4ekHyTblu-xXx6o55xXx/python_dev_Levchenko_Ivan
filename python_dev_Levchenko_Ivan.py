import sqlite3
import datetime
from flask import Flask, request, jsonify

app = Flask(__name__)

def init_db1():
    conn = sqlite3.connect('db1.sqlite')
    c = conn.cursor()
    # Таблицы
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

#Данные, если таблица users пуста
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        users = [
            (1, 'alice@mail.com', 'alice'),
            (2, 'bob@mail.com', 'bob'),
            (3, 'charlie@mail.com', 'charlie')
        ]
        c.executemany("INSERT INTO users (id, email, login) VALUES (?, ?, ?)", users)

        blogs = [
            (1, 1, 'Блог Алисы', 'Про путешествия'),
            (2, 2, 'Блог Боба', 'Про технологии')
        ]
        c.executemany("INSERT INTO blog (id, owner_id, name, description) VALUES (?, ?, ?, ?)", blogs)

        posts = [
            (1, 'Мой первый пост', 'Текст поста...', 1, 1),
            (2, 'Как программировать на Python', 'Много букв', 2, 2),
            (3, 'Ещё один пост', 'Содержимое', 1, 1)
        ]
        c.executemany("INSERT INTO post (id, header, text, author_id, blog_id) VALUES (?, ?, ?, ?, ?)", posts)

    conn.commit()
    conn.close()

def init_db2():
    conn = sqlite3.connect('db2.sqlite')
    c = conn.cursor()
#space_type
    c.execute('''CREATE TABLE IF NOT EXISTS space_type (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )''')
#event_type
    c.execute('''CREATE TABLE IF NOT EXISTS event_type (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )''')
#logs (с post_id для комментариев)
    c.execute('''CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        datetime TEXT NOT NULL,
        user_id INTEGER NOT NULL,
        space_type_id INTEGER NOT NULL,
        event_type_id INTEGER NOT NULL,
        post_id INTEGER,
        FOREIGN KEY (space_type_id) REFERENCES space_type(id),
        FOREIGN KEY (event_type_id) REFERENCES event_type(id)
    )''')

#Заполнение справочников
    c.execute("SELECT COUNT(*) FROM space_type")
    if c.fetchone()[0] == 0:
        spaces = [(1, 'global'), (2, 'blog'), (3, 'post')]
        c.executemany("INSERT INTO space_type (id, name) VALUES (?, ?)", spaces)

    c.execute("SELECT COUNT(*) FROM event_type")
    if c.fetchone()[0] == 0:
        events = [(1, 'login'), (2, 'comment'), (3, 'create_post'), (4, 'delete_post'), (5, 'logout')]
        c.executemany("INSERT INTO event_type (id, name) VALUES (?, ?)", events)

#Тестовые логи
    c.execute("SELECT COUNT(*) FROM logs")
    if c.fetchone()[0] == 0:
        now = datetime.datetime.now()
        day1 = now - datetime.timedelta(days=2)
        day2 = now - datetime.timedelta(days=1)

        logs_data = [
            (1, day1.isoformat(), 1, 1, 1, None),   #login
            (2, day1.isoformat(), 1, 3, 2, 1),      #comment на пост 1
            (3, day1.isoformat(), 1, 3, 2, 1),      #ещё комментарий
            (4, day1.isoformat(), 1, 2, 3, None),   #create_post
            (5, day1.isoformat(), 1, 1, 5, None),   #logout
            (6, day2.isoformat(), 2, 1, 1, None),   #login
            (7, day2.isoformat(), 2, 3, 2, 2),      #comment на пост 2
            (8, day2.isoformat(), 2, 1, 5, None),   #logout
            (9, day2.isoformat(), 3, 1, 1, None),   #login
            (10, day2.isoformat(), 3, 1, 5, None),  #logout
        ]
        c.executemany("INSERT INTO logs (id, datetime, user_id, space_type_id, event_type_id, post_id) VALUES (?, ?, ?, ?, ?, ?)", logs_data)

    conn.commit()
    conn.close()

#Инициализация
init_db1()
init_db2()

def get_user_id_by_login(login):
    conn = sqlite3.connect('db1.sqlite')
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE login = ?", (login,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

def get_post_info(post_id):
    """Возвращает (header, author_login) для поста"""
    conn = sqlite3.connect('db1.sqlite')
    c = conn.cursor()
    c.execute('''
        SELECT p.header, u.login
        FROM post p
        JOIN users u ON p.author_id = u.id
        WHERE p.id = ?
    ''', (post_id,))
    row = c.fetchone()
    conn.close()
    return row if row else (None, None)

@app.route('/api/comments', methods=['GET'])
def get_comments():
    login = request.args.get('login')
    if not login:
        return jsonify({"error": "Missing login parameter"}), 400

    user_id = get_user_id_by_login(login)
    if user_id is None:
        return jsonify({"error": "User not found"}), 404

    conn = sqlite3.connect('db2.sqlite')
    c = conn.cursor()
#Получаем id типа события 'comment'
    c.execute("SELECT id FROM event_type WHERE name = 'comment'")
    comment_type_id = c.fetchone()[0]

    c.execute('''
        SELECT post_id, COUNT(*) as cnt
        FROM logs
        WHERE user_id = ? AND event_type_id = ?
        GROUP BY post_id
    ''', (user_id, comment_type_id))
    rows = c.fetchall()
    conn.close()

    result = []
    for post_id, cnt in rows:
        if post_id is None:
            continue
        header, author_login = get_post_info(post_id)
        if header is None:
            continue  # пост мог быть удалён
        result.append({
            "login": login,
            "post_header": header,
            "author_login": author_login,
            "comments_count": cnt
        })

    return jsonify(result)

@app.route('/api/general', methods=['GET'])
def get_general():
    login = request.args.get('login')
    if not login:
        return jsonify({"error": "Missing login parameter"}), 400

    user_id = get_user_id_by_login(login)
    if user_id is None:
        return jsonify({"error": "User not found"}), 404

    conn = sqlite3.connect('db2.sqlite')
    c = conn.cursor()
    # Получаем id нужных типов
    c.execute("SELECT id FROM event_type WHERE name = 'login'")
    login_id = c.fetchone()[0]
    c.execute("SELECT id FROM event_type WHERE name = 'logout'")
    logout_id = c.fetchone()[0]
    c.execute("SELECT id FROM space_type WHERE name = 'blog'")
    blog_space_id = c.fetchone()[0]

    c.execute('''
        SELECT
            date(datetime) as dt,
            SUM(CASE WHEN event_type_id = ? THEN 1 ELSE 0 END) as logins,
            SUM(CASE WHEN event_type_id = ? THEN 1 ELSE 0 END) as logouts,
            SUM(CASE WHEN space_type_id = ? THEN 1 ELSE 0 END) as blog_actions
        FROM logs
        WHERE user_id = ?
        GROUP BY dt
        ORDER BY dt
    ''', (login_id, logout_id, blog_space_id, user_id))

    rows = c.fetchall()
    conn.close()

    result = [
        {
            "date": r[0],
            "logins": r[1],
            "logouts": r[2],
            "blog_actions": r[3]
        }
        for r in rows
    ]
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5000)