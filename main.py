# main.py
from fastapi import FastAPI, Depends, Request, Form, HTTPException, UploadFile, File
from db import getDB
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List

# 加入 Session 中介軟體
from starlette.middleware.sessions import SessionMiddleware

templates = Jinja2Templates(directory="templates")

from routes.upload import router as upload_router
from routes.dbQuery import router as db_router
import posts

# Include the router
app = FastAPI()

# ===== 新增：加入 Session 中介軟體 =====
app.add_middleware(
    SessionMiddleware,
    secret_key="your-secret-key-change-in-production-please",  # 記得改成更安全的密鑰
    max_age=None,  # Session 不過期
    same_site="lax",
    https_only=False,  # 正式環境改為 True
)

# prefix will be prepended before the route
app.include_router(upload_router, prefix="/api") 
app.include_router(db_router, prefix="/api")

# ===== Pydantic Models (新增：用於評價系統) =====
class FreelancerRatingCreate(BaseModel):
    quality_rating: int
    efficiency_rating: int
    attitude_rating: int
    comment: Optional[str] = None

class ClientRatingCreate(BaseModel):
    requirement_clarity_rating: int
    acceptance_difficulty_rating: int
    attitude_rating: int
    comment: Optional[str] = None

# ===== 登入路由 =====
@app.post("/login")
async def login(
    request: Request,
    account: str = Form(...),
    password: str = Form(...),
    conn = Depends(getDB)
):
    # 從資料庫查詢使用者
    user = await posts.getUsers(conn,account)
    # 驗證使用者
    if user!= None and user["account"] == account and user["password"] == password:
        # 登入成功，將使用者資訊存入 Session
        request.session["user"] = user["username"]
        request.session["account"] = user["account"]
        request.session["role"] = user["role"]
        # 判別使用者身分及導入至不同介面
        if request.session["role"] == "client":
            postLists = await posts.getList(conn)
            return templates.TemplateResponse("clientForm.html", {"request": request, "user": user, "postLists": postLists})
        else:
            postLists = await posts.getList(conn)
            return templates.TemplateResponse("contractorForm.html", {"request": request, "user": user, "postLists": postLists})
    elif user == None:
        return HTMLResponse(
			"帳號不存在 <a href='/registerForm.html'> 立即註冊 </a>", 
			status_code=401
		)
    else:
        # 密碼錯誤
        return HTMLResponse(
			"帳號或密碼錯誤 <a href='/loginForm.html'> 重新登入</a>", 
			status_code=401
		)

#簡易版，直接讀檔存檔
@app.post("/upload_file")
async def upload_file(
	uploadedFile: UploadFile = File(...),
	id:str=Form(...),
	conn=Depends(getDB) ):

	contents = await uploadedFile.read()

	#危險!!! 若要使用原檔名，應該先檢查檔名是否安全
	#參考下面的safeFilename()
	with open(f"www/uploads/{uploadedFile.filename}", "wb") as f:
		f.write(contents)
	status = 'submitted'
	await posts.setUploadFile(conn, id, uploadedFile.filename, status)
	return RedirectResponse(url=f"/postDetail/{id}", status_code=302)

# ===== 註冊路由 =====
@app.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    account: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    conn = Depends(getDB)
):
    await posts.register(conn, username, account, password, role)
    return RedirectResponse(url="/loginForm.html", status_code=302)

# ===== 登出路由 =====
@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/loginForm.html")

# ===== 原有路由 =====
@app.get("/")
async def root(request: Request, conn=Depends(getDB)):
    return RedirectResponse(url="/loginForm.html")

@app.get("/file/{p:path}")
async def getPath(p: str):
    return {"yourPath": p}

@app.get("/url/")
async def getParam(a: int, b: int=5, c: str | None=None):
    return {"Aa": a, "Bb": b, "Cc": c}

@app.get("/jump")
def redirect():
    return RedirectResponse(url="/", status_code=302)

@app.get("/postDetail/{id}")
async def readPost(request: Request, id: int, conn=Depends(getDB)):
    postDetail = await posts.getPostFromID(conn, id)
    proposals = await posts.getProposals(conn)
    proposalfiles = await posts.getproposalfiles(conn, id)

    # 先取出所有 issue
    issues_raw = await posts.getIssues(conn, id)
    issues = []
    for issue in issues_raw:
        # 取出該 issue 的留言
        comments = await posts.getComments(conn, issue["id"])
        issue["comments"] = comments
        issues.append(issue)

    user = {
        "username": request.session.get("user"),
        "account": request.session.get("account"),
        "role": request.session.get("role")
    }

    return templates.TemplateResponse(
        "postDetail.html",
        {
            "request": request,
            "user": user,
            "postdetail": postDetail,
            "proposals": proposals,
            "proposalfiles": proposalfiles,
            "issues": issues
        }
    )

@app.get("/delete/{id}")
async def delPost(request: Request, id: int, conn=Depends(getDB)):
    await posts.deletePost(conn, id)
    return RedirectResponse(url="/homepage", status_code=302)

@app.get("/modifyPost/{id}.html")
async def modify_get_form(request: Request, id: int, conn=Depends(getDB)):
    postDetail = await posts.getPostFromID(conn, id)
    return templates.TemplateResponse("modifyPost.html", {
        "request": request,
        "postdetail": postDetail,
    })

@app.post("/modifyPost/{id}")
async def modify_Post(
    request: Request,
    id: int,
    title: str=Form(...),
    content: str=Form(...),
    expectedquotation: str=Form(...),
    conn=Depends(getDB)
):
    await posts.modifyPost(conn, title, content, expectedquotation, id)
    return RedirectResponse(url="/homepage", status_code=302)   

@app.get("/proposalForm/{id}.html")
async def postStat(request: Request, id: int, conn=Depends(getDB)):
    proposal = await posts.getProposalFromID(conn, id)
    postdetail = await posts.getPostFromID(conn,id)
    user = {
        "username": request.session.get("user"),
        "account": request.session.get("account"),
        "role": request.session.get("role")
    }
    return templates.TemplateResponse("proposalForm.html", {
        "request": request, 
        "proposal": proposal,
        "postdetail": postdetail,
        "user": user
    })

@app.post("/acceptProposal/{id}")
async def acceptprops(
    request: Request, 
    id: int,
    proposer: str = Form(...),  
    quote: int = Form(...),      
    conn = Depends(getDB)
):
    status = 'assigned'
    await posts.acceptProposal(conn, id, proposer, quote, status)
    return RedirectResponse(url="/homepage", status_code=303)

@app.post("/addPost")
async def addPost(
    request: Request,
    title: str=Form(...),
    content: str=Form(...),
    expectedquotation: str=Form(...),
    expirydate: str=Form(...),
    conn=Depends(getDB)
):
    status = "open"
    client = request.session.get("user")

    # 將 "2025-12-02T15:47" 轉換成 "2025年12月02日下午3時47分"
    if expirydate:
        # 解析日期時間字串
        dt = datetime.fromisoformat(expirydate)

        # 判斷上午/下午
        if dt.hour < 12:
            period = "上午"
            display_hour = dt.hour if dt.hour != 0 else 12
        else:
            period = "下午"
            display_hour = dt.hour - 12 if dt.hour != 12 else 12

        # 格式化為中文格式
        expirydate_formatted = f"{dt.year}年{dt.month:02d}月{dt.day:02d}日{period}{display_hour}時{dt.minute:02d}分"   
    else:
        expirydate_formatted = ""

    await posts.addPost(conn, title, content, expectedquotation, status, client, expirydate_formatted, expirydate)
    return RedirectResponse(url="/homepage", status_code=302)

@app.get("/homepage")
async def acceptprop(request: Request, conn=Depends(getDB)):
    user = {
            "username": request.session.get("user"),
            "account": request.session.get("account"),
            "role": request.session.get("role")
        }
    if user["role"] == "client":
        postLists = await posts.getList(conn)
        return templates.TemplateResponse("clientForm.html", {"request": request, "user": user, "postLists": postLists})
    else:
        postLists = await posts.getList(conn)
        return templates.TemplateResponse("contractorForm.html", {"request": request, "user": user, "postLists": postLists})

@app.post("/submitProposal/{id}")
async def submitprop(
    request:Request,
    id: int,
    quote: int = Form(...),
    message: str = Form(...),
    proposalplan: UploadFile = File(...),
    conn =Depends(getDB)  
):
    proposer = request.session.get("user")

    # 上傳檔案到 uploads 資料夾
    if proposalplan and proposalplan.filename:
        # 讀取檔案內容
        contents = await proposalplan.read()

        # 儲存檔案到 www/uploads/
        filename = proposalplan.filename
        file_path = f"www/uploads/{filename}N{str(id)}P{proposer}"
        with open(file_path, "wb") as f:
            f.write(contents)

    # 提交提案資料（傳遞檔名字串）
    await posts.submitProposal(conn, id, proposer, quote, message, filename)

    return RedirectResponse(url=f"/postDetail/{id}", status_code=302)

@app.post("/submitfile/{id}")
async def submitprop(
    request:Request,
    id: int,
    quote: int = Form(...),
    message: str = Form(...),
    proposalplan: UploadFile = File(...),
    conn =Depends(getDB)
):
    proposer = request.session.get("user")

    # 上傳檔案到 uploads 資料夾
    if proposalplan and proposalplan.filename:
        # 讀取檔案內容
        contents = await proposalplan.read()

        # 儲存檔案到 www/uploads/
        filename = proposalplan.filename
        file_path = f"www/uploads/{filename}N{str(id)}P{proposer}"
        with open(file_path, "wb") as f:
            f.write(contents)

    # 提交提案資料（傳遞檔名字串）
    await posts.submitProposal(conn, id, proposer, quote, message, filename)

    return RedirectResponse(url=f"/postDetail/{id}", status_code=302)

@app.get("/acceptSubmission/{id}")
async def acceptsubmit(request:Request, id: int, conn=Depends(getDB)):
    status = 'completed'
    await posts.acceptSubmission(conn,id,status)
    return RedirectResponse(url=f"/postDetail/{id}", status_code=302)

@app.get("/rejectSubmission/{id}")
async def rejectSubmit(request:Request, id:int, conn=Depends(getDB)):
    status = 'rejected'
    await posts.rejectSubmission(conn, id, status)
    return RedirectResponse(url=f"/postDetail/{id}", status_code=302)

@app.get("/historyProjects")
async def myProposals(request: Request, conn=Depends(getDB)):
    user = {
        "username": request.session.get("user"),
        "account": request.session.get("account"),
        "role": request.session.get("role")
    }
    # 獲取歷史專案
    historyProjects = await posts.getHistoryProjects(conn, user["username"], user["role"])
    return templates.TemplateResponse("historyProjects.html", {
        "request": request, 
        "user": user, 
        "historyProjects": historyProjects
    })
# 提交issue
@app.post("/submitIssue/{post_id}")
async def submitIssue(
    request: Request,
    post_id: int,
    title: str = Form(...),
    description: str = Form(...),
    conn = Depends(getDB)
):
    user = request.session.get("user")
    await posts.addIssue(conn, post_id, title, description, user)
    return RedirectResponse(url=f"/postDetail/{post_id}", status_code=302)
# 關閉issue
@app.post("/closeIssue/{issue_id}")
async def closeIssue(issue_id: int, conn=Depends(getDB)):
    await posts.closeIssue(conn, issue_id)
    # 找出該 issue 的 post_id 以便導回原頁
    async with conn.cursor() as cur:
        await cur.execute("SELECT post_id FROM issues WHERE id = %s", (issue_id,))
        row = await cur.fetchone()
        post_id = row["post_id"]
    return RedirectResponse(url=f"/postDetail/{post_id}", status_code=302)

@app.post("/submitComment/{issue_id}")
async def submitComment(
    request: Request,
    issue_id: int,
    content: str = Form(...),
    conn = Depends(getDB)
):
    user = request.session.get("user")
    await posts.addComment(conn, issue_id, user, content)
    async with conn.cursor() as cur:
        await cur.execute("SELECT post_id FROM issues WHERE id = %s", (issue_id,))
        row = await cur.fetchone()
        post_id = row["post_id"]
    return RedirectResponse(url=f"/postDetail/{post_id}", status_code=302)


# --- 評價系統 (Rating System) 整合版 ---
# 註：所有具體的資料庫操作邏輯 (檢查權限、檢查狀態、寫入評價) 都已改為呼叫 posts 模組。
# 您需要在 posts.py 中實作對應的 async function。

# [評價]委託人評價接案人
@app.post("/projects/{project_id}/rate-freelancer", tags=["Rating"])
async def rate_freelancer(
    request: Request,
    project_id: int,
    rating: FreelancerRatingCreate,
    conn = Depends(getDB)
):
    """委託人(甲方) 對接案人(乙方)評價"""
    user_account = request.session.get("account")
    user_role = request.session.get("role")

    if not user_account:
        raise HTTPException(status_code=401, detail="Please login first")
    
    # 呼叫 posts.py 中的邏輯進行處理
    # 預期 posts.rate_freelancer 會處理：檢查專案是否存在、是否為擁有者、專案是否完成、是否重複評價、寫入資料
    try:
        result = await posts.rate_freelancer(conn, project_id, user_account, rating.dict())
        if result.get("status") == "error":
             raise HTTPException(status_code=400, detail=result.get("message"))
        return {"message": "Rating submitted successfully"}
    except Exception as e:
        import traceback
        traceback.print_exc()  # 這會讓錯誤詳細印在終端機
        print(f"Error in rate_freelancer: {e}")
        # 直接回傳錯誤訊息給前端
        raise HTTPException(status_code=500, detail=f"DEBUG ERROR: {str(e)}")

# [評價]接案人評價委託人
@app.post("/projects/{project_id}/rate-client", tags=["Rating"])
async def rate_client(
    request: Request,
    project_id: int,
    rating: ClientRatingCreate,
    conn = Depends(getDB)
):
    """接案人(乙方) 對委託人(甲方)評價"""
    user_account = request.session.get("account")
    
    if not user_account:
        raise HTTPException(status_code=401, detail="Please login first")

    try:
        # 呼叫 posts.py 中的邏輯
        result = await posts.rate_client(conn, project_id, user_account, rating.dict())
        if result.get("status") == "error":
             raise HTTPException(status_code=400, detail=result.get("message"))
        return {"message": "Rating submitted successfully"}
    except Exception as e:
        print(f"Error in rate_client: {e}")
        raise HTTPException(status_code=500, detail="Internal Server Error or Logic not implemented in posts.py")

# [查詢]查看接案人的平均評價
@app.get("/freelancers/{freelancer_username}/rating", tags=["Rating"])
async def get_freelancer_rating(
    freelancer_username: str,
    conn = Depends(getDB)
):
    """查詢接案人的平均評分與評論"""
    # 這裡將原本的 ID 改為 username 以符合您系統的設計
    rating_data = await posts.get_freelancer_rating(conn, freelancer_username)
    
    if not rating_data:
        raise HTTPException(status_code=404, detail="Freelancer not found or no ratings")
        
    return rating_data

# [查詢]查看委託人的平均評價
@app.get("/clients/{client_username}/rating", tags=["Rating"])
async def get_client_rating(
    client_username: str,
    conn = Depends(getDB)
):
    """查詢委託人的平均評分與評論"""
    rating_data = await posts.get_client_rating(conn, client_username)
    
    if not rating_data:
        raise HTTPException(status_code=404, detail="Client not found or no ratings")
        
    return rating_data

# [檢查]檢查當前用戶是否已評價特定接案人
@app.get("/projects/{project_id}/check-freelancer-rating", tags=["Rating"])
async def check_freelancer_rating(
    request: Request,
    project_id: int,
    conn = Depends(getDB)
):
    """檢查當前用戶(委託人)是否已評價該專案的接案人"""
    user_account = request.session.get("account")
    if not user_account:
        return {"has_rated": False}
        
    has_rated = await posts.check_freelancer_rated(conn, project_id, user_account)
    return {"has_rated": has_rated}

# [檢查]檢查當前用戶是否已評價特定委託人
@app.get("/projects/{project_id}/check-client-rating", tags=["Rating"])
async def check_client_rating(
    request: Request,
    project_id: int,
    conn = Depends(getDB)
):
    """檢查當前用戶(接案人)是否已評價該專案的委託人"""
    user_account = request.session.get("account")
    if not user_account:
        return {"has_rated": False}
        
    has_rated = await posts.check_client_rated(conn, project_id, user_account)
    return {"has_rated": has_rated}

app.mount("/", StaticFiles(directory="www"))