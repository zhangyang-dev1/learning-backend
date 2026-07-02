from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, Text, Enum, ForeignKey, JSON, create_engine
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime
from enum import Enum as PyEnum
import config

Base = declarative_base()


# ========== 枚举定义 ==========
class UserRole(str, PyEnum):
    STUDENT = "student"
    PARENT = "parent"
    ADMIN = "admin"


class Subject(str, PyEnum):
    MATH = "math"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"


class MasteryLevel(str, PyEnum):
    MASTERED = "mastered"
    MEDIUM = "medium"
    WEAK = "weak"
    CRITICAL = "critical"


class AlertType(str, PyEnum):
    WEAK = "weak_knowledge"
    DECAY = "decay_risk"
    DANGER = "danger_zone"


class MessageType(str, PyEnum):
    SYSTEM = "system"
    USER = "user"


# ========== 数据模型 ==========
class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    email = Column(String(100), unique=True, nullable=True)
    full_name = Column(String(100), nullable=True)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.STUDENT)
    current_subject = Column(Enum(Subject), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    customer = relationship("Customer", back_populates="user", uselist=False)
    knowledge_points = relationship("KnowledgePoint", back_populates="user")
    tasks = relationship("Task", back_populates="user")
    messages = relationship("ChatMessage", back_populates="user")
    alerts = relationship("Alert", back_populates="user")


class Customer(Base):
    """客户档案表"""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    name = Column(String(50), nullable=False)
    age = Column(Integer, nullable=True)
    grade = Column(String(20), nullable=True)
    school = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    address = Column(String(200), nullable=True)
    total_learning_hours = Column(Float, default=0.0)
    average_accuracy = Column(Float, default=0.0)
    weak_knowledge_count = Column(Integer, default=0)
    knowledge_mastery = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="customer")
    learning_records = relationship("LearningRecord", back_populates="customer")


class LearningRecord(Base):
    """学习记录表"""
    __tablename__ = "learning_records"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    date = Column(DateTime, default=datetime.utcnow)
    duration_minutes = Column(Integer, nullable=False)
    correct_count = Column(Integer, default=0)
    total_count = Column(Integer, default=0)
    accuracy = Column(Float, default=0.0)
    subject = Column(Enum(Subject), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("Customer", back_populates="learning_records")


class KnowledgePoint(Base):
    """知识点表"""
    __tablename__ = "knowledge_points"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    subject = Column(Enum(Subject), nullable=False)
    mastery_level = Column(Enum(MasteryLevel), default=MasteryLevel.MEDIUM)
    accuracy = Column(Float, default=0.0)
    correct_count = Column(Integer, default=0)
    total_count = Column(Integer, default=0)
    consecutive_low_count = Column(Integer, default=0)
    consecutive_high_count = Column(Integer, default=0)
    last_review_date = Column(DateTime, default=datetime.utcnow)
    is_alert = Column(Boolean, default=False)
    tags = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="knowledge_points")
    tasks = relationship("Task", back_populates="knowledge_point")
    alerts = relationship("Alert", back_populates="knowledge_point")


class Task(Base):
    """学习任务表"""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="pending")
    priority = Column(Integer, default=0)
    due_date = Column(DateTime, nullable=True)
    scheduled_date = Column(DateTime, default=datetime.utcnow)
    is_review = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="tasks")
    knowledge_point = relationship("KnowledgePoint", back_populates="tasks")


class ChatMessage(Base):
    """对话消息表"""
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    session_id = Column(String(50), nullable=False)
    message_type = Column(Enum(MessageType), nullable=False)
    content = Column(Text, nullable=False)
    chart_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="messages")


class Alert(Base):
    """数据预警表"""
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    knowledge_point_id = Column(Integer, ForeignKey("knowledge_points.id"), nullable=True)
    alert_type = Column(Enum(AlertType), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="alerts")
    knowledge_point = relationship("KnowledgePoint", back_populates="alerts")


class OCRAnalysis(Base):
    """OCR识别记录表"""
    __tablename__ = "ocr_analysis"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    image_path = Column(String(500), nullable=False)
    recognized_text = Column(Text, nullable=True)
    subject = Column(Enum(Subject), nullable=True)
    result = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")


# ========== 数据库初始化 ==========
engine = create_engine(
    config.settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in config.settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_database():
    """初始化数据库表"""
    Base.metadata.create_all(bind=engine)

    # 创建默认管理员和示例数据
    db = SessionLocal()
    try:
        from utils import get_password_hash
        # 创建管理员
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin = User(
                username="admin",
                password_hash=get_password_hash("admin123"),
                full_name="系统管理员",
                role=UserRole.ADMIN,
                current_subject=Subject.MATH
            )
            db.add(admin)
            db.commit()

            # 创建学员小李
            student = db.query(User).filter(User.username == "xiaoli").first()
            if not student:
                student = User(
                    username="xiaoli",
                    password_hash=get_password_hash("123456"),
                    full_name="小李",
                    role=UserRole.STUDENT,
                    current_subject=Subject.MATH
                )
                db.add(student)
                db.commit()

                # 创建客户档案
                customer = Customer(
                    user_id=student.id,
                    name="小李",
                    age=18,
                    grade="高三",
                    school="重点中学",
                    phone="13800138000",
                    total_learning_hours=120.5,
                    average_accuracy=73.5,
                    weak_knowledge_count=5,
                    knowledge_mastery=68.0
                )
                db.add(customer)

                # 创建示例知识点
                kp_data = [
                    ("函数与导数", 65.0),
                    ("三角函数", 70.0),
                    ("数列", 75.0),
                    ("立体几何", 80.0),
                    ("解析几何", 60.0)
                ]
                for name, acc in kp_data:
                    kp = KnowledgePoint(
                        user_id=student.id,
                        name=name,
                        subject=Subject.MATH,
                        mastery_level=MasteryLevel.MEDIUM,
                        accuracy=acc,
                        total_count=10,
                        tags=["高中数学", "重点"]
                    )
                    db.add(kp)

                # 创建学习记录
                import random
                from datetime import datetime, timedelta
                for i in range(30):
                    record = LearningRecord(
                        customer_id=customer.id,
                        date=datetime.utcnow() - timedelta(days=i),
                        duration_minutes=random.randint(30, 90),
                        correct_count=random.randint(5, 10),
                        total_count=10,
                        accuracy=random.randint(50, 90),
                        subject=Subject.MATH
                    )
                    db.add(record)
                db.commit()
    finally:
        db.close()