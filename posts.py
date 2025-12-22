from psycopg_pool import AsyncConnectionPool #使用connection pool
from datetime import datetime as datetime_dt
import datetime

async def getList(conn):
	async with conn.cursor() as cur:
		# 先取得所有專案
		sql="select * from posts order by id desc;"
		await cur.execute(sql)
		rows = await cur.fetchall()
		for row in rows:
			sql="select * from proposals where id = %s;"
			await cur.execute(sql,(row["id"],))
			rows_proposals = await cur.fetchall()
			datetime_object = datetime_dt.strptime(row["expirydate"], '%Y-%m-%dT%H:%M')
			if row["status"] == "open" and datetime_object < datetime_dt.now() and rows_proposals == []:
				sql = "UPDATE posts SET status = %s WHERE id = %s"
				await cur.execute(sql,('outdated', row["id"],))
			elif row["status"] == "open" and datetime_object < datetime_dt.now() and rows_proposals != []:
				sql = "UPDATE posts SET status = %s WHERE id = %s"
				await cur.execute(sql,('expired', row["id"],))
			else:
				pass
		return rows
	
async def getPostFromID(conn, id):
	async with conn.cursor() as cur:
		sql="select * from posts where id = %s;"
		await cur.execute(sql,(id,))
		row = await cur.fetchone()
		return row

async def getProposals(conn):
	async with conn.cursor() as cur:
		sql = "SELECT * FROM proposals"
		await cur.execute(sql)
		rows = await cur.fetchall()
		return rows
	
async def getProposalFromID(conn, id):
	async with conn.cursor() as cur:
		sql="select * from proposals where id = %s;"
		await cur.execute(sql,(id,))
		rows = await cur.fetchall()
		return rows

async def deletePost(conn, id):
	async with conn.cursor() as cur:
		sql="delete from posts where id = %s;"
		await cur.execute(sql,(id,))
		return True
	
async def modifyPost(conn, title, content, expectedquotation, id):
	async with conn.cursor() as cur:
		sql = "UPDATE posts SET title = %s, content = %s, expectedquotation = %s WHERE id = %s"
		await cur.execute(sql,(title, content, expectedquotation, id,))
		return True

async def acceptProposal(conn, id, proposer, quote, status):
	async with conn.cursor() as cur:
		sql = "UPDATE posts SET status = %s, contractor = %s, finalquotation = %s WHERE id = %s"
		await cur.execute(sql,(status, proposer, quote, id,))
		return True

async def addPost(conn, title, content, expectedquotation, status, client, expirydate_formatted, expirydate):
	async with conn.cursor() as cur:
		sql = "insert into posts (title, content, expectedquotation, status, client, expirydate_formatted, expirydate) values (%s,%s,%s,%s,%s,%s,%s);"
		await cur.execute(sql,(title,content,expectedquotation,status,client,expirydate_formatted, expirydate))
		return True

async def setUploadFile(conn, id, filename, status):
	async with conn.cursor() as cur:
		sql1="update posts set filename=%s, status=%s where id=%s;"
		sql2 = """
			WITH A AS (
				SELECT COALESCE(COUNT(*), 0)+1 AS number 
				FROM proposalfiles 
				WHERE id = %s
			)
			INSERT INTO proposalfiles (id, filename, number) 
			SELECT %s, %s, number 
			FROM A
		"""
		await cur.execute(sql1,(filename, status, id,))
		await cur.execute(sql2,(id, id, filename,))
		return True
	
async def register(conn, username, account, password, role):
	async with conn.cursor() as cur:
		sql = "insert into users (username, account, password, role) values (%s,%s,%s,%s);"
		await cur.execute(sql,(username, account, password, role,))
		return True

async def getUsers(conn, account):
	async with conn.cursor() as cur:
		sql = "SELECT * FROM users Where account = %s"
		await cur.execute(sql,(account,))
		row = await cur.fetchone()
		return row
	
async def submitProposal(conn, id, proposer, quote, message, proposalplan):
	async with conn.cursor() as cur:
		sql = "insert into proposals (id, proposer, quote, message, proposalplan) values (%s,%s,%s,%s,%s)"
		await cur.execute(sql,(id,proposer,quote,message,proposalplan))
		return True
	
async def acceptSubmission(conn, id, status):
	async with conn.cursor() as cur:
		sql = "UPDATE posts SET status = %s WHERE id = %s"
		await cur.execute(sql,(status,id,))
		return True

async def rejectSubmission(conn, id, status):
	async with conn.cursor() as cur:
		sql = "UPDATE posts SET status = %s WHERE id = %s"
		await cur.execute(sql,(status,id,))
		return True

async def getHistoryProjects(conn, username, role):
	async with conn.cursor() as cur:
		if role == 'client':
			# 委託人查看自己發布的已完成專案
			sql = "SELECT * FROM posts WHERE client = %s AND status = 'completed' OR status = 'outdated' ORDER BY id DESC;"
			await cur.execute(sql, (username,))
		else:
			# 接案人查看自己接案的已完成專案
			sql = "SELECT * FROM posts WHERE contractor = %s AND status = 'completed' ORDER BY id DESC;"
			await cur.execute(sql, (username,))
		rows = await cur.fetchall()
		return rows
	
async def getproposalfiles(conn, id):
	async with conn.cursor() as cur:
		sql = "SELECT * FROM proposalfiles WHERE id = %s"
		await cur.execute(sql, (id,))
		rows = await cur.fetchall()
		return rows
# ===== Issue Tracker 功能 =====

# 新增 Issue
async def addIssue(conn, post_id, title, description, user):
    async with conn.cursor() as cur:
        sql = """
            INSERT INTO issues (post_id, title, description, status, created_at, "user")
            VALUES (%s, %s, %s, %s, NOW(), %s)
        """
        await cur.execute(sql, (post_id, title, description, 'open', user))
        return True

# 取得某專案的所有 Issue
async def getIssues(conn, post_id):
    async with conn.cursor() as cur:
        sql = "SELECT * FROM issues WHERE post_id = %s ORDER BY created_at DESC"
        await cur.execute(sql, (post_id,))
        rows = await cur.fetchall()
        return rows

# 關閉 Issue
async def closeIssue(conn, issue_id):
    async with conn.cursor() as cur:
        sql = "UPDATE issues SET status = %s WHERE id = %s"
        await cur.execute(sql, ('closed', issue_id))
        return True

# 新增留言
async def addComment(conn, issue_id, user, content):
    async with conn.cursor() as cur:
        sql = """
            INSERT INTO comments (issue_id, "user", content, created_at)
            VALUES (%s, %s, %s, NOW())
        """
        await cur.execute(sql, (issue_id, user, content))
        return True

# 取得留言
async def getComments(conn, issue_id):
    async with conn.cursor() as cur:
        sql = 'SELECT * FROM comments WHERE issue_id = %s ORDER BY created_at ASC'
        await cur.execute(sql, (issue_id,))
        rows = await cur.fetchall()
        return rows

