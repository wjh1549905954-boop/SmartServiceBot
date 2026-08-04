from pyclbr import Class
from sqlalchemy import Column, Integer, String, Text, ForeignKey, create_engine, DateTime, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import json

Base = declarative_base()

class Channel(Base):
    """渠道表，存储电商渠道基本信息"""
    __tablename__ = 'channels'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_name = Column(String(50), unique=True, nullable=False, comment='渠道名称')
    description = Column(String(255), comment='渠道描述')
    
    # 关联关系 - 一个渠道可以有多个店铺
    shops = relationship('Shop', back_populates='channel', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f"<Channel(channel_name='{self.channel_name}')>"


class Shop(Base):
    """店铺表，存储店铺基本信息"""
    __tablename__ = 'shops'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_id = Column(Integer, ForeignKey('channels.id'), nullable=False)
    shop_id = Column(String(100), nullable=False, comment='店铺ID')
    shop_name = Column(String(100), nullable=False, comment='店铺名称')
    shop_logo = Column(String(255), nullable=True, comment='店铺logo')
    description = Column(String(255), comment='店铺描述')
    
    # 关联关系 - 多个店铺属于一个渠道，一个店铺可以有多个账号
    channel = relationship('Channel', back_populates='shops')
    accounts = relationship('Account', back_populates='shop', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Shop(shop_id='{self.shop_id}', shop_name='{self.shop_name}', channel='{self.channel.channel_name if self.channel else None}')>" 


class Account(Base):
    """账号表，存储店铺账号信息"""
    __tablename__ = 'accounts'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(Integer, ForeignKey('shops.id'), nullable=False)
    user_id = Column(String(100), nullable=False, comment='用户ID')
    username = Column(String(100), nullable=False, comment='登录用户名')
    password = Column(String(255), nullable=False, comment='登录密码')
    cookies = Column(Text, comment='存储登录cookies信息的JSON字符串')
    status = Column(Integer, default=None, comment='账号状态: None-未验证, 0-休息,1-在线, 3-离线')
    
    # 关联关系 - 多个账号属于一个店铺
    shop = relationship('Shop', back_populates='accounts')
    
    def __repr__(self):
        return f"<Account(username='{self.username}', password='{self.password}', shop='{self.shop.shop_name if self.shop else None}')>"

    
class Keyword(Base):
    """关键词表，存储关键词信息"""
    __tablename__ = 'keywords'

    id = Column(Integer, primary_key=True, autoincrement=True)
    keyword = Column(String(100), nullable=False, comment='关键词')

    def __repr__(self):
        return f"<Keyword(keyword='{self.keyword}')>"


class ProhibitedWord(Base):
    """违禁词表，存储拼多多客服违禁词"""
    __tablename__ = 'prohibited_words'

    id = Column(Integer, primary_key=True, autoincrement=True)
    word = Column(String(100), nullable=False, comment='违禁词')
    category = Column(String(50), nullable=False, comment='违禁词类别')
    severity = Column(String(20), default='medium', comment='严重级别: critical/high/medium/low')
    suggestion = Column(String(255), comment='建议替代方案')
    penalty = Column(String(255), comment='违规处罚说明')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def __repr__(self):
        return f"<ProhibitedWord(word='{self.word}', category='{self.category}')>"


class KeywordReply(Base):
    """关键词回复模板表"""
    __tablename__ = 'keyword_replies'

    id = Column(Integer, primary_key=True, autoincrement=True)
    keyword = Column(String(100), nullable=False, comment='关键词')
    category = Column(String(50), default='其他', comment='回复类别')
    template = Column(String(500), nullable=False, comment='回复模板内容')
    is_auto_reply = Column(Integer, default=1, comment='是否自动回复: 1-是, 0-否')
    priority = Column(Integer, default=1, comment='优先级')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def __repr__(self):
        return f"<KeywordReply(keyword='{self.keyword}', template='{self.template[:30]}...')>"


class ComplianceLog(Base):
    """合规日志表，记录违禁词检测日志"""
    __tablename__ = 'compliance_logs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(String(100), comment='店铺ID')
    user_id = Column(String(100), comment='用户ID')
    from_uid = Column(String(100), comment='发送者UID')
    content = Column(Text, comment='违规内容')
    severity = Column(String(20), comment='严重级别')
    category = Column(String(50), comment='违禁词类别')
    word = Column(String(100), comment='违禁词')
    position = Column(Integer, comment='违禁词位置')
    detected_at = Column(DateTime, default=datetime.now, comment='检测时间')
    handled = Column(Integer, default=0, comment='是否已处理: 1-是, 0-否')

    def __repr__(self):
        return f"<ComplianceLog(shop_id='{self.shop_id}', severity='{self.severity}')>"


class ManualReplySession(Base):
    """人工回复会话表，记录需要人工回复的用户"""
    __tablename__ = 'manual_reply_sessions'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(String(100), nullable=False, comment='店铺ID')
    shop_name = Column(String(100), comment='店铺名称')
    user_id = Column(String(100), nullable=False, comment='用户ID')
    from_uid = Column(String(100), nullable=False, comment='消费者UID')
    consumer_name = Column(String(100), comment='消费者名称')
    trigger_reason = Column(String(255), comment='触发人工回复的原因')
    trigger_content = Column(Text, comment='触发人工回复的消息内容')
    status = Column(Integer, default=0, comment='状态: 0-待处理, 1-正在处理, 2-已完成')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    completed_at = Column(DateTime, comment='完成时间')

    def __repr__(self):
        return f"<ManualReplySession(shop_id='{self.shop_id}', shop_name='{self.shop_name}', from_uid='{self.from_uid}', status={self.status})>"


class SpecialUser(Base):
    """特殊用户标记表，记录需要特殊处理的用户"""
    __tablename__ = 'special_users'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(String(100), nullable=False, comment='店铺ID')
    from_uid = Column(String(100), nullable=False, comment='消费者UID')
    consumer_name = Column(String(100), comment='消费者名称')
    tag_type = Column(String(50), nullable=False, comment='标记类型: 白嫖用户/优质客户/黑名单等')
    reply_action = Column(String(255), default='🌹🌹🌹', comment='自动回复内容')
    is_active = Column(Integer, default=1, comment='是否启用: 1-启用, 0-禁用')
    note = Column(Text, comment='备注说明')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def __repr__(self):
        return f"<SpecialUser(shop_id='{self.shop_id}', from_uid='{self.from_uid}', tag_type='{self.tag_type}')>"


class KnowledgeBase(Base):
    """知识库表，记录知识库元数据"""
    __tablename__ = 'knowledge_bases'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment='知识库名称')
    category = Column(String(50), nullable=False, comment='知识库类别: 产品知识/售后政策/常见问题/店铺介绍等')
    format_type = Column(String(20), nullable=False, comment='文件格式: json/csv/pdf/docx/xlsx/text')
    file_path = Column(String(255), comment='文件路径')
    content_count = Column(Integer, default=0, comment='内容条数')
    description = Column(Text, comment='知识库描述')
    is_active = Column(Integer, default=1, comment='是否启用: 1-启用, 0-禁用')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def __repr__(self):
        return f"<KnowledgeBase(name='{self.name}', category='{self.category}', format='{self.format_type}')>"


class ShopKnowledge(Base):
    """店铺-知识库关联表"""
    __tablename__ = 'shop_knowledge'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(String(100), nullable=False, comment='店铺ID')
    knowledge_id = Column(Integer, ForeignKey('knowledge_bases.id'), nullable=False, comment='知识库ID')
    priority = Column(Integer, default=1, comment='优先级，数字越大优先级越高')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')

    def __repr__(self):
        return f"<ShopKnowledge(shop_id='{self.shop_id}', knowledge_id={self.knowledge_id})>"


class KnowledgeContent(Base):
    """知识库内容表，存储具体的知识条目"""
    __tablename__ = 'knowledge_contents'

    id = Column(Integer, primary_key=True, autoincrement=True)
    knowledge_id = Column(Integer, ForeignKey('knowledge_bases.id'), nullable=False, comment='知识库ID')
    title = Column(String(255), comment='标题/问题')
    content = Column(Text, nullable=False, comment='内容/回答')
    keywords = Column(String(500), comment='关键词，逗号分隔')
    category = Column(String(50), comment='内容分类')
    source = Column(String(100), comment='来源')
    is_active = Column(Integer, default=1, comment='是否启用: 1-启用, 0-禁用')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def __repr__(self):
        return f"<KnowledgeContent(knowledge_id={self.knowledge_id}, title='{self.title}')>"


class ProductRecommendLog(Base):
    """商品推荐日志表，记录所有商品推荐请求和处理详情"""
    __tablename__ = 'product_recommend_logs'

    id = Column(Integer, primary_key=True, autoincrement=True)
    shop_id = Column(String(100), nullable=False, comment='店铺ID')
    shop_name = Column(String(100), comment='店铺名称')
    user_id = Column(String(100), nullable=False, comment='用户ID')
    from_uid = Column(String(100), nullable=False, comment='消费者UID')
    consumer_message = Column(Text, comment='消费者原始消息')
    status = Column(String(20), nullable=False, default='success', comment='处理状态: success/failed/fallback')
    products_count = Column(Integer, default=0, comment='获取到的商品总数')
    recommended_count = Column(Integer, default=0, comment='实际推荐的商品数')
    top_product_name = Column(String(255), comment='首推商品名称')
    top_product_id = Column(String(100), comment='首推商品ID')
    current_season = Column(String(20), comment='当前季节')
    error_type = Column(String(100), comment='错误类型（失败时记录）')
    error_message = Column(Text, comment='错误详情（失败时记录）')
    manual_reply_triggered = Column(Integer, default=0, comment='是否触发人工回复: 1-是, 0-否')
    processing_time_ms = Column(Integer, comment='处理耗时（毫秒）')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')

    def __repr__(self):
        return f"<ProductRecommendLog(shop_id='{self.shop_id}', status='{self.status}', from_uid='{self.from_uid}')>"




