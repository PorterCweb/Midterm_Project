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
			
			# 確保 expirydate 存在且格式正確
			if row["expirydate"]:
				try:
					datetime_object = datetime_dt.strptime(row["expirydate"], '%Y-%m-%dT%H:%M')
					if row["status"] == "open" and datetime_object < datetime_dt.now() and rows_proposals == []:
						sql = "UPDATE posts SET status = %s WHERE id = %s"
						await cur.execute(sql,('outdated', row["id"],))
					elif row["status"] == "open" and datetime_object < datetime_dt.now() and rows_proposals != []:
						sql = "UPDATE posts SET status = %s WHERE id = %s"
						await cur.execute(sql,('expired', row["id"],))
					else:
						pass
				except ValueError:
					pass # 日期格式錯誤則忽略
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
			sql = "SELECT * FROM posts WHERE client = %s AND (status = 'completed' OR status = 'outdated') ORDER BY id DESC;"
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

# ==========================================
# ===== 以下為新增的評價系統 (Rating System) 邏輯 =====
# ==========================================

async def rate_freelancer(conn, project_id, rater_account, rating_data):
    """
    處理委託人評價接案人
    """
    async with conn.cursor() as cur:
        # 1. 取得評分者(委託人)資訊
        await cur.execute("SELECT id, username FROM users WHERE account = %s", (rater_account,))
        rater = await cur.fetchone()
        if not rater:
            return {"status": "error", "message": "User not found"}

        # 2. 取得專案資訊
        await cur.execute("SELECT * FROM posts WHERE id = %s", (project_id,))
        post = await cur.fetchone()
        if not post:
            return {"status": "error", "message": "Project not found"}

        # 3. 驗證權限與狀態
        # 注意：posts table 儲存的是 username (client)
        if post['client'] != rater['username']:
            return {"status": "error", "message": "Only project owner can rate freelancer"}
        
        if post['status'] != 'completed':
            return {"status": "error", "message": "Project must be completed before rating"}
        
        if not post['contractor']:
            return {"status": "error", "message": "No contractor assigned to this project"}

        # 4. 取得被評分者(接案人) ID
        await cur.execute("SELECT id FROM users WHERE username = %s", (post['contractor'],))
        freelancer = await cur.fetchone()
        if not freelancer:
            return {"status": "error", "message": "Freelancer user not found"}

        # 5. 檢查是否重複評分
        await cur.execute(
            "SELECT 1 FROM freelancer_ratings WHERE project_id = %s AND rated_by_id = %s",
            (project_id, rater['id'])
        )
        if await cur.fetchone():
            return {"status": "error", "message": "You have already rated this freelancer for this project"}

        # 6. 寫入評價
        sql = """
            INSERT INTO freelancer_ratings 
            (project_id, freelancer_id, rated_by_id, quality_rating, efficiency_rating, attitude_rating, comment, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """
        await cur.execute(sql, (
            project_id, 
            freelancer['id'], 
            rater['id'],
            rating_data['quality_rating'],
            rating_data['efficiency_rating'],
            rating_data['attitude_rating'],
            rating_data['comment']
        ))
        return {"status": "success"}

async def rate_client(conn, project_id, rater_account, rating_data):
    """
    處理接案人評價委託人
    """
    async with conn.cursor() as cur:
        # 1. 取得評分者(接案人)資訊
        await cur.execute("SELECT id, username FROM users WHERE account = %s", (rater_account,))
        rater = await cur.fetchone()
        if not rater:
            return {"status": "error", "message": "User not found"}

        # 2. 取得專案資訊
        await cur.execute("SELECT * FROM posts WHERE id = %s", (project_id,))
        post = await cur.fetchone()
        if not post:
            return {"status": "error", "message": "Project not found"}

        # 3. 驗證權限與狀態
        # 注意：posts table 儲存的是 username (contractor)
        if post['contractor'] != rater['username']:
            return {"status": "error", "message": "Only the assigned contractor can rate client"}
        
        if post['status'] != 'completed':
            return {"status": "error", "message": "Project must be completed before rating"}

        # 4. 取得被評分者(委託人) ID
        await cur.execute("SELECT id FROM users WHERE username = %s", (post['client'],))
        client = await cur.fetchone()
        if not client:
            return {"status": "error", "message": "Client user not found"}

        # 5. 檢查是否重複評分
        await cur.execute(
            "SELECT 1 FROM client_ratings WHERE project_id = %s AND rated_by_id = %s",
            (project_id, rater['id'])
        )
        if await cur.fetchone():
            return {"status": "error", "message": "You have already rated this client for this project"}

        # 6. 寫入評價
        sql = """
            INSERT INTO client_ratings 
            (project_id, client_id, rated_by_id, requirement_clarity_rating, acceptance_difficulty_rating, attitude_rating, comment, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
        """
        await cur.execute(sql, (
            project_id, 
            client['id'], 
            rater['id'],
            rating_data['requirement_clarity_rating'],
            rating_data['acceptance_difficulty_rating'],
            rating_data['attitude_rating'],
            rating_data['comment']
        ))
        return {"status": "success"}

async def get_freelancer_rating(conn, username):
    async with conn.cursor() as cur:
        # 取得使用者 ID
        await cur.execute("SELECT id FROM users WHERE username = %s", (username,))
        user = await cur.fetchone()
        if not user:
            return None
            
        user_id = user['id']

        # 取得統計資料
        sql_stats = """
            SELECT 
                COUNT(*) as total,
                COALESCE(AVG(quality_rating), 0) as avg_quality,
                COALESCE(AVG(efficiency_rating), 0) as avg_efficiency,
                COALESCE(AVG(attitude_rating), 0) as avg_attitude
            FROM freelancer_ratings 
            WHERE freelancer_id = %s
        """
        await cur.execute(sql_stats, (user_id,))
        stats = await cur.fetchone()

        # 取得評論列表
        sql_comments = """
            SELECT comment, created_at 
            FROM freelancer_ratings 
            WHERE freelancer_id = %s AND comment IS NOT NULL AND comment != ''
            ORDER BY created_at DESC
        """
        await cur.execute(sql_comments, (user_id,))
        comments = await cur.fetchall()

        # 計算總平均
        avg_overall = 0
        if stats['total'] > 0:
            avg_overall = (stats['avg_quality'] + stats['avg_efficiency'] + stats['avg_attitude']) / 3

        return {
            "username": username,
            "total_ratings": stats['total'],
            "average_quality": round(float(stats['avg_quality']), 1),
            "average_efficiency": round(float(stats['avg_efficiency']), 1),
            "average_attitude": round(float(stats['avg_attitude']), 1),
            "average_overall": round(float(avg_overall), 1),
            "comments": comments
        }

async def get_client_rating(conn, username):
    async with conn.cursor() as cur:
        # 取得使用者 ID
        await cur.execute("SELECT id FROM users WHERE username = %s", (username,))
        user = await cur.fetchone()
        if not user:
            return None
            
        user_id = user['id']

        # 取得統計資料
        sql_stats = """
            SELECT 
                COUNT(*) as total,
                COALESCE(AVG(requirement_clarity_rating), 0) as avg_clarity,
                COALESCE(AVG(acceptance_difficulty_rating), 0) as avg_difficulty,
                COALESCE(AVG(attitude_rating), 0) as avg_attitude
            FROM client_ratings 
            WHERE client_id = %s
        """
        await cur.execute(sql_stats, (user_id,))
        stats = await cur.fetchone()

        # 取得評論列表
        sql_comments = """
            SELECT comment, created_at 
            FROM client_ratings 
            WHERE client_id = %s AND comment IS NOT NULL AND comment != ''
            ORDER BY created_at DESC
        """
        await cur.execute(sql_comments, (user_id,))
        comments = await cur.fetchall()

        # 計算總平均
        avg_overall = 0
        if stats['total'] > 0:
            avg_overall = (stats['avg_clarity'] + stats['avg_difficulty'] + stats['avg_attitude']) / 3

        return {
            "username": username,
            "total_ratings": stats['total'],
            "average_requirement_clarity": round(float(stats['avg_clarity']), 1),
            "average_acceptance_difficulty": round(float(stats['avg_difficulty']), 1),
            "average_attitude": round(float(stats['avg_attitude']), 1),
            "average_overall": round(float(avg_overall), 1),
            "comments": comments
        }

async def check_freelancer_rated(conn, project_id, rater_account):
    """檢查委託人是否已評價該專案"""
    async with conn.cursor() as cur:
        await cur.execute("SELECT id FROM users WHERE account = %s", (rater_account,))
        user = await cur.fetchone()
        if not user:
            return False
            
        sql = "SELECT 1 FROM freelancer_ratings WHERE project_id = %s AND rated_by_id = %s"
        await cur.execute(sql, (project_id, user['id']))
        return await cur.fetchone() is not None

async def check_client_rated(conn, project_id, rater_account):
    """檢查接案人是否已評價該專案"""
    async with conn.cursor() as cur:
        await cur.execute("SELECT id FROM users WHERE account = %s", (rater_account,))
        user = await cur.fetchone()
        if not user:
            return False
            
        sql = "SELECT 1 FROM client_ratings WHERE project_id = %s AND rated_by_id = %s"
        await cur.execute(sql, (project_id, user['id']))
        return await cur.fetchone() is not None