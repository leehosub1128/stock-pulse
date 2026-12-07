"""Public posts show only usernames, never private profile information."""
from .database import connect
from .errors import APIError
from datetime import datetime, timezone


def text(value, label, maximum):
    value = value.strip()
    if not 1 <= len(value) <= maximum or any(ord(c) < 32 and c not in '\n\r\t' for c in value):
        raise APIError(f'{label}은 1~{maximum}자로 입력하세요.')
    return value


def page_number(page):
    page = int(page)
    if not 1 <= page <= 10000:
        raise APIError('페이지가 올바르지 않습니다.')
    return page


def posts(query='', page=1):
    page = page_number(page)
    if len(query) > 120:
        raise APIError('검색어는 120자 이내로 입력하세요.')
    with connect() as db:
        rows = db.execute('''SELECT p.id, p.user_id AS authorId, u.username AS author, p.title,
            p.created_at AS createdAt, p.updated_at AS updatedAt,
            (SELECT count(*) FROM comments c WHERE c.post_id=p.id AND c.deleted_at IS NULL) AS commentCount
            FROM posts p JOIN users u ON u.id=p.user_id
            WHERE p.deleted_at IS NULL AND (instr(lower(p.title),lower(?))>0 OR instr(lower(p.body),lower(?))>0)
            ORDER BY p.id DESC LIMIT 21 OFFSET ?''', (query, query, (page - 1) * 20)).fetchall()
    return {'items': [dict(r) for r in rows[:20]], 'page': page, 'hasNext': len(rows) > 20}


def post(post_id, page=1):
    page = page_number(page)
    with connect() as db:
        row = db.execute('''SELECT p.id, p.user_id AS authorId, u.username AS author, p.title, p.body,
            p.created_at AS createdAt, p.updated_at AS updatedAt FROM posts p JOIN users u ON u.id=p.user_id
            WHERE p.id=? AND p.deleted_at IS NULL''', (int(post_id),)).fetchone()
        if not row:
            raise APIError('게시글이 없거나 삭제되었습니다.', 404)
        comments = db.execute('''SELECT c.id, c.user_id AS authorId, u.username AS author,
            c.body, c.created_at AS createdAt, c.updated_at AS updatedAt FROM comments c JOIN users u ON u.id=c.user_id
            WHERE c.post_id=? AND c.deleted_at IS NULL ORDER BY c.id LIMIT 51 OFFSET ?''',
            (int(post_id), (page - 1) * 50)).fetchall()
    return {'post': dict(row), 'comments': [dict(c) for c in comments[:50]], 'page': page, 'hasNext': len(comments) > 50}


def create(user_id, body, comment=False):
    content = text(body.get('body', ''), '내용', 1000 if comment else 4000)
    title = '' if comment else text(body.get('title', ''), '제목', 120)
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        count = db.execute('''SELECT
            (SELECT count(*) FROM posts WHERE user_id=? AND created_at>=strftime('%Y-%m-%dT%H:%M:%SZ','now','-1 minute')) +
            (SELECT count(*) FROM comments WHERE user_id=? AND created_at>=strftime('%Y-%m-%dT%H:%M:%SZ','now','-1 minute'))''',
            (user_id, user_id)).fetchone()[0]
        if count >= 5:
            raise APIError('글과 댓글은 합쳐서 1분에 5개까지 작성할 수 있습니다.', 429)
        if comment:
            post_id = int(body.get('postId', '0'))
            if not db.execute('SELECT id FROM posts WHERE id=? AND deleted_at IS NULL', (post_id,)).fetchone():
                raise APIError('게시글이 없거나 삭제되었습니다.', 404)
            cursor = db.execute('INSERT INTO comments(post_id,user_id,body) VALUES(?,?,?)', (post_id, user_id, content))
        else:
            cursor = db.execute('INSERT INTO posts(user_id,title,body) VALUES(?,?,?)', (user_id, title, content))
        return {'id': cursor.lastrowid}


def edit(user_id, body, comment=False):
    content = text(body.get('body', ''), '내용', 1000 if comment else 4000)
    item_id = int(body.get('id', '0'))
    title = None if comment else text(body.get('title', ''), '제목', 120)
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        previous = owned_item(db, user_id, item_id, comment)
        save_revision(db, previous, title, content, comment)
    return {'ok': True}


def save_revision(db, previous, title, content, comment, restored_from=None):
    if previous['body'] == content and (comment or previous['title'] == title):
        return False
    item_id = previous['id']
    table = 'comments' if comment else 'posts'
    now = datetime.now(timezone.utc).isoformat()
    db.execute('''INSERT INTO community_revisions(post_id,comment_id,title,body,saved_at,replaced_at,restored_from)
        VALUES(?,?,?,?,?,?,?)''', (None if comment else item_id, item_id if comment else None,
        None if comment else previous['title'], previous['body'], previous['updated_at'] or previous['created_at'], now, restored_from))
    assignments, values = ('body=?,updated_at=?', [content, now]) if comment else ('title=?,body=?,updated_at=?', [title, content, now])
    db.execute(f'UPDATE {table} SET {assignments} WHERE id=?', (*values, item_id))
    return True


def restore(user_id, body, comment=False):
    item_id, revision_id = int(body.get('id', '0')), int(body.get('revisionId', '0'))
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = owned_item(db, user_id, item_id, comment)
        column = 'comment_id' if comment else 'post_id'
        version = db.execute(f'SELECT * FROM community_revisions WHERE id=? AND {column}=?', (revision_id, item_id)).fetchone()
        if not version:
            raise APIError('해당 글의 수정 이력을 찾을 수 없습니다.', 404)
        if body.get('expectedSavedAt') != (current['updated_at'] or current['created_at']):
            raise APIError('내용이 변경되었습니다. 이력을 다시 열고 확인한 뒤 복원하세요.', 409)
        changed = save_revision(db, current, version['title'], version['body'], comment, revision_id)
    return {'ok': True, 'changed': changed}


def owned_item(db, user_id, item_id, comment):
    table = 'comments' if comment else 'posts'
    parent = 'AND EXISTS(SELECT 1 FROM posts WHERE posts.id=comments.post_id AND posts.deleted_at IS NULL)' if comment else ''
    row = db.execute(f'SELECT * FROM {table} WHERE id=? AND user_id=? AND deleted_at IS NULL {parent}', (item_id, user_id)).fetchone()
    if not row:
        raise APIError('본인이 작성한 삭제되지 않은 글만 수정하거나 이력을 볼 수 있습니다.', 403)
    return row


def history(user_id, item_id, comment=False, page=1):
    page = page_number(page)
    with connect() as db:
        db.execute('BEGIN')
        current = owned_item(db, user_id, int(item_id), comment)
        column = 'comment_id' if comment else 'post_id'
        rows = db.execute(f'''SELECT id,title,body,saved_at AS savedAt,replaced_at AS replacedAt,restored_from AS restoredFrom
            FROM community_revisions WHERE {column}=? ORDER BY id DESC LIMIT 21 OFFSET ?''',
            (int(item_id), (page - 1) * 20)).fetchall()
    return {'current': {'title': None if comment else current['title'], 'body': current['body'],
                       'savedAt': current['updated_at'] or current['created_at']},
            'items': [dict(row) for row in rows[:20]], 'page': page, 'hasNext': len(rows) > 20}


def remove(user_id, item_id, comment=False):
    table = 'comments' if comment else 'posts'
    with connect() as db:
        changed = db.execute(f"UPDATE {table} SET deleted_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=? AND deleted_at IS NULL",
                             (int(item_id), user_id)).rowcount
        if not changed:
            raise APIError('삭제할 수 없습니다. 본인이 작성한 글인지 확인하세요.', 403)
    return {'ok': True}
