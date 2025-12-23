from psycopg_pool import AsyncConnectionPool #使用connection pool
from psycopg.rows import dict_row
import os 
from dotenv import(
    load_dotenv,
    find_dotenv
)
load_dotenv(dotenv_path=find_dotenv())
# db.py

#DATABASE_URL = f"dbname={defaultDB} user={dbUser} password={dbPassword} host={dbHost} port={dbPort}"
#網址若有特殊符號要注意
<<<<<<< HEAD
DATABASE_URL = "postgresql://db_mate2:7sXDSFSXeHw1H3uzuQNCtXwsWlxYjvBM@dpg-d4s2vdv5r7bs73f5ma10-a.singapore-postgres.render.com/db_114se_finalproject"
=======
DATABASE_URL = "postgresql://db_mate1:BEuiSHcULMKXIrnTl47JutmSW0u4mFiK@dpg-d4s2vdv5r7bs73f5ma10-a.singapore-postgres.render.com/db_114se_finalproject"

>>>>>>> origin/tsou
#宣告變數，預設為None
_pool: AsyncConnectionPool | None = None

#取得DB連線物件
async def getDB():
	global _pool
	if _pool is None:
		#lazy create, 等到main.py來呼叫時再啟用 _pool
		_pool = AsyncConnectionPool(
			conninfo=DATABASE_URL,
			kwargs={"row_factory": dict_row}, #設定查詢結果以dictionary方式回傳
			open=False #不直接開啟
		)
		await _pool.open() #等待開啟完成
	#使用with context manager，當結束時自動關閉連線
	async with _pool.connection() as conn:
		#使用yeild generator傳回連線物件
		yield conn
