# main.py
from fastapi import FastAPI, Depends, Request, Form, HTTPException, UploadFile, File
from db import getDB
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from datetime import datetime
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



app.mount("/", StaticFiles(directory="www"))