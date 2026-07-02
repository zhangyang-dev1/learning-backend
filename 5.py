# ---------- 用户认证路由 ----------
auth_router = APIRouter(prefix="/api/auth", tags=["用户认证"])


@auth_router.post("/login")
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == user_data.username).first()
    if not user or not verify_password(user_data.password, user.password_hash):
        return Response.error("用户名或密码错误", 401)
    if not user.is_active:
        return Response.error("账户已被禁用", 403)
    access_token = create_access_token(
        data={"sub": user.username, "user_id": user.id, "role": user.role.value},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return Response.success({
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role.value,
            "current_subject": user.current_subject.value if user.current_subject else None
        }
    })


@auth_router.post("/switch-role")
async def switch_role(role_data: UserRoleSwitch, current_user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == current_user.id).first()
    user.role = role_data.role
    if role_data.subject:
        user.current_subject = role_data.subject
    db.commit()
    db.refresh(user)
    return Response.success({"message": f"角色已切换为 {role_data.role.value}", "user": UserInfo.from_orm(user)})


@auth_router.get("/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return Response.success(UserInfo.from_orm(current_user))


app.include_router(auth_router)

# ---------- 客户档案路由 ----------
customer_router = APIRouter(prefix="/api/customer", tags=["客户档案"])


@customer_router.get("/{customer_id}")
async def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return Response.error("客户不存在", 404)
    return Response.success(CustomerInfo.from_orm(customer))


@customer_router.post("/")
async def create_customer(customer_data: CustomerCreate, db: Session = Depends(get_db)):
    if customer_data.user_id:
        user = db.query(User).filter(User.id == customer_data.user_id).first()
        if not user:
            return Response.error("关联用户不存在", 404)
    customer = Customer(**customer_data.dict())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return Response.success(CustomerInfo.from_orm(customer), "客户创建成功")


@customer_router.put("/{customer_id}")
async def update_customer(customer_id: int, customer_data: CustomerUpdate, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return Response.error("客户不存在", 404)
    for key, value in customer_data.dict(exclude_unset=True).items():
        setattr(customer, key, value)
    db.commit()
    db.refresh(customer)
    return Response.success(CustomerInfo.from_orm(customer), "客户更新成功")


@customer_router.delete("/{customer_id}")
async def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return Response.error("客户不存在", 404)
    db.delete(customer)
    db.commit()
    return Response.success(message="客户删除成功")


@customer_router.get("/user/{user_id}")
async def get_customer_by_user(user_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.user_id == user_id).first()
    if not customer:
        return Response.error("客户不存在", 404)
    return Response.success(CustomerInfo.from_orm(customer))


app.include_router(customer_router)

# ---------- 数据看板路由 ----------
dashboard_router = APIRouter(prefix="/api/dashboard", tags=["数据看板"])


@dashboard_router.get("/stats/{customer_id}")
async def get_dashboard_stats(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return Response.error("客户不存在", 404)

    knowledge_points = db.query(KnowledgePoint).filter(KnowledgePoint.user_id == customer.user_id).all()
    records = db.query(LearningRecord).filter(LearningRecord.customer_id == customer_id).order_by(
        LearningRecord.date.desc()).all()

    knowledge_mastery = calculate_knowledge_mastery(knowledge_points)

    now = datetime.utcnow()
    week_start = now - timedelta(days=now.weekday())
    week_records = [r for r in records if r.date >= week_start]
    weekly_hours = sum(r.duration_minutes for r in week_records) / 60

    weak_count = sum(1 for kp in knowledge_points if kp.mastery_level.value in ["weak", "critical"])
    avg_accuracy = customer.average_accuracy

    current_week_hours = sum(r.duration_minutes for r in week_records)
    last_week_start = week_start - timedelta(days=7)
    last_week_records = [r for r in records if last_week_start <= r.date < week_start]
    last_week_hours = sum(r.duration_minutes for r in last_week_records)
    growth_rate = calculate_growth_rate(current_week_hours, last_week_hours)

    weekly_data = {"days": [], "hours": [], "accuracy": []}
    for i in range(7):
        day = week_start + timedelta(days=i)
        day_records = [r for r in records if r.date.date() == day.date()]
        day_hours = sum(r.duration_minutes for r in day_records) / 60
        day_accuracy = sum(r.accuracy for r in day_records) / len(day_records) if day_records else 0
        weekly_data["days"].append(day.strftime("%Y-%m-%d"))
        weekly_data["hours"].append(round(day_hours, 1))
        weekly_data["accuracy"].append(round(day_accuracy, 1))

    stats = DashboardStats(
        knowledge_mastery=round(knowledge_mastery, 1),
        weekly_learning_hours=round(weekly_hours, 1),
        weak_knowledge_count=weak_count,
        average_accuracy=round(avg_accuracy, 1),
        weekly_growth_rate=round(growth_rate, 1),
        weekly_data=weekly_data
    )
    return Response.success(stats.dict())

app.include_router(dashboard_router)

# --- 知识图谱路由 ---
knowledge_router = APIRouter(prefix="/api/knowledge", tags=["知识图谱"])

@knowledge_router.get("/user/{user_id}")
async def get_knowledge_points(user_id: int, db: Session = Depends(get_db)):
    points = db.query(KnowledgePoint).filter(KnowledgePoint.user_id == user_id).all()
    return Response.success([KnowledgePointInfo.from_orm(p) for p in points])

@knowledge_router.post("/")
async def create_knowledge_point(kp_data: KnowledgePointCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == kp_data.user_id).first()
    if not user:
        return Response.error(message="用户不存在", code=404)
    kp = KnowledgePoint(**kp_data.dict())
    db.add(kp)
    db.commit()
    db.refresh(kp)
    return Response.success(KnowledgePointInfo.from_orm(kp), message="知识点创建成功")


@knowledge_router.put("/{kp_id}")
async def update_knowledge_point(kp_id: int, kp_data: KnowledgePointUpdate, db: Session = Depends(get_db)):
    kp = db.query(KnowledgePoint).filter(KnowledgePoint.id == kp_id).first()
    if not kp:
        return Response.error("知识点不存在", 404)
    for key, value in kp_data.dict(exclude_unset=True).items():
        setattr(kp, key, value)
    db.commit()
    db.refresh(kp)
    return Response.success(KnowledgePointInfo.from_orm(kp), "知识点更新成功")


@knowledge_router.post("/{kp_id}/record-practice")
async def record_practice(kp_id: int, is_correct: bool, db: Session = Depends(get_db)):
    kp = db.query(KnowledgePoint).filter(KnowledgePoint.id == kp_id).first()
    if not kp:
        return Response.error("知识点不存在", 404)

    kp.total_count += 1
    if is_correct:
        kp.correct_count += 1
        kp.consecutive_low_count = 0
        kp.consecutive_high_count += 1
    else:
        kp.consecutive_low_count += 1
        kp.consecutive_high_count = 0

    kp.accuracy = round((kp.correct_count / kp.total_count) * 100, 2)
    kp.mastery_level = calculate_mastery_level(kp.accuracy)

    if check_weak_alert(kp.consecutive_low_count):
        kp.is_alert = True
        alert = Alert(
            user_id=kp.user_id,
            knowledge_point_id=kp.id,
            alert_type=AlertType.WEAK,
            title=f"知识点 '{kp.name}' 连续3次正确率低于50%",
            description=f"当前正确率: {kp.accuracy}%, 连续错误次数: {kp.consecutive_low_count}"
        )
        db.add(alert)

    if check_mastered_condition(kp.consecutive_high_count):
        kp.mastery_level = MasteryLevel.MASTERED

    kp.last_review_date = datetime.utcnow()
    db.commit()
    db.refresh(kp)

    return Response.success({
        "knowledge_point": KnowledgePointInfo.from_orm(kp),
        "is_alert": kp.is_alert,
        "mastery_level": kp.mastery_level.value
    }, "练习记录已更新")


@knowledge_router.get("/{kp_id}/decay-risk")
async def check_decay_risk(kp_id: int, db: Session = Depends(get_db)):
    kp = db.query(KnowledgePoint).filter(KnowledgePoint.id == kp_id).first()
    if not kp:
        return Response.error("知识点不存在", 404)
    has_risk = check

    # ... 前面是路由代码 ...

    # ========== 注册所有路由 ==========

    app.include_router(auth_router)
    app.include_router(customer_router)
    app.include_router(dashboard_router)
    app.include_router(knowledge_router)

    # ========== 健康检查 ==========
    @app.get("/")
    async def root():
        return {
            "code": 200,
            "message": f"{app.title} v{app.version} 运行正常",
            "data": {"timestamp": datetime.utcnow().isoformat()}
        }

    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

# ========= 启动入口 =========
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "4:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )