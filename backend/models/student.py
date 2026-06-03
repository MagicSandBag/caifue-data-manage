from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from database import Base


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_id = Column(Integer, ForeignKey("channels.id"), comment="归属渠道")

    # 下单数据字段（对应 xlsx "下单数据" sheet 表头）
    order_time = Column(String(50), comment="下单时间")
    order_platform = Column(String(50), comment="下单平台")
    influencer_nickname = Column(String(100), comment="达人昵称")
    order_no = Column(String(100), comment="订单编号")
    prize = Column(String(200), comment="获得抽奖赠品")
    phone = Column(String(20), comment="下单手机号")
    account_no = Column(String(100), comment="开户账号")
    parent_name = Column(String(100), comment="家长称呼")
    teacher = Column(String(100), comment="添加老师")
    order_remark = Column(Text, comment="订单备注")
    phone_call_status = Column(String(200), comment="电话沟通状态")
    refund_requested = Column(String(20), comment="是否申请退款")
    retained = Column(String(20), comment="是否挽留")
    refund_reason = Column(Text, comment="退款原因")
    refund_time = Column(String(50), comment="退款完成时间")
    course_revoked = Column(String(20), comment="是否使课程失效")
    other_remark = Column(Text, comment="其他备注")
    form_filled = Column(String(20), comment="是否填表")
    confirmed_continue = Column(String(20), comment="是否确认继续")
    shipping_content = Column(String(200), comment="寄送内容")
    shipping_address = Column(Text, comment="邮寄地址")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
