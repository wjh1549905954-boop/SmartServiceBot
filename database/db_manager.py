import os
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from typing import List, Dict, Any, Optional, Union
from utils.logger_loguru import get_logger
from database.models import Base, Channel, Shop, Account, Keyword, ProhibitedWord, ManualReplySession, SpecialUser, KnowledgeBase, ShopKnowledge, KnowledgeContent, ProductRecommendLog

class DatabaseManager:
    """数据库管理类，提供数据库操作的封装"""
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        """单例模式实现"""
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: str = './temp/channel_shop.db'):
        """初始化数据库连接
        
        Args:
            db_path: 数据库文件路径
        """
        if self._initialized:
            return
            
        # 确保数据库目录存在
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # 创建数据库引擎
        self.engine = create_engine(f'sqlite:///{db_path}')
        self.Session = sessionmaker(bind=self.engine)
        
        # 创建表结构
        Base.metadata.create_all(self.engine)
        
        self._initialized = True
        self.logger = get_logger()    
        # 初始化数据库
        self.init_db()

    def init_db(self):
        """初始化渠道信息"""
        self.add_channel("pinduoduo", "拼多多")


    def get_session(self):
        """获取数据库会话"""
        return self.Session()
    
    # 渠道相关操作
    def add_channel(self, channel_name: str, description: str = None) -> bool:
        """添加渠道
        
        Args:
            channel_name: 渠道名称
            description: 渠道描述
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            # 检查渠道是否已存在
            existing = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if existing:
                return True
                
            # 创建新渠道
            channel = Channel(channel_name=channel_name, description=description)
            session.add(channel)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加渠道失败: {str(e)}")
            return False
        finally:
            session.close()

    # ==================== 知识库管理 ====================
    
    def add_knowledge_base(self, name: str, category: str, format_type: str, 
                           file_path: str = None, description: str = None) -> bool:
        """添加知识库
        
        Args:
            name: 知识库名称
            category: 知识库类别
            format_type: 文件格式
            file_path: 文件路径
            description: 知识库描述
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            existing = session.query(KnowledgeBase).filter(
                KnowledgeBase.name == name
            ).first()
            
            if existing:
                self.logger.warning(f"知识库已存在: name={name}")
                return False
            
            new_kb = KnowledgeBase(
                name=name,
                category=category,
                format_type=format_type,
                file_path=file_path,
                description=description,
                is_active=1
            )
            session.add(new_kb)
            session.commit()
            self.logger.info(f"成功添加知识库: name={name}, category={category}, format={format_type}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加知识库失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_all_knowledge_bases(self) -> List[Dict[str, Any]]:
        """获取所有知识库
        
        Returns:
            List[Dict]: 知识库列表
        """
        session = self.get_session()
        try:
            kbs = session.query(KnowledgeBase).filter(
                KnowledgeBase.is_active == 1
            ).order_by(KnowledgeBase.created_at.desc()).all()
            
            return [{
                'id': kb.id,
                'name': kb.name,
                'category': kb.category,
                'format_type': kb.format_type,
                'file_path': kb.file_path,
                'content_count': kb.content_count,
                'description': kb.description,
                'is_active': kb.is_active,
                'created_at': kb.created_at.isoformat() if kb.created_at else None,
            } for kb in kbs]
        except SQLAlchemyError as e:
            self.logger.error(f"获取知识库列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def get_knowledge_base(self, kb_id: int) -> Optional[Dict[str, Any]]:
        """获取单个知识库信息
        
        Args:
            kb_id: 知识库ID
            
        Returns:
            Optional[Dict]: 知识库信息或None
        """
        session = self.get_session()
        try:
            kb = session.query(KnowledgeBase).filter(
                KnowledgeBase.id == kb_id
            ).first()
            
            if not kb:
                return None
            
            return {
                'id': kb.id,
                'name': kb.name,
                'category': kb.category,
                'format_type': kb.format_type,
                'file_path': kb.file_path,
                'content_count': kb.content_count,
                'description': kb.description,
                'is_active': kb.is_active,
                'created_at': kb.created_at.isoformat() if kb.created_at else None,
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取知识库失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def update_knowledge_base(self, kb_id: int, name: str = None, category: str = None,
                               format_type: str = None, description: str = None, content_count: int = None) -> bool:
        """更新知识库信息
        
        Args:
            kb_id: 知识库ID
            name: 知识库名称
            category: 知识库类别
            format_type: 文件格式
            description: 知识库描述
            content_count: 内容条数
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            kb = session.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
            
            if not kb:
                return False
            
            if name is not None:
                kb.name = name
            if category is not None:
                kb.category = category
            if format_type is not None:
                kb.format_type = format_type
            if description is not None:
                kb.description = description
            if content_count is not None:
                kb.content_count = content_count
            
            session.commit()
            self.logger.info(f"成功更新知识库: kb_id={kb_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新知识库失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def delete_knowledge_base(self, kb_id: int) -> bool:
        """删除知识库
        
        Args:
            kb_id: 知识库ID
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            kb = session.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
            
            if not kb:
                return False
            
            session.delete(kb)
            session.commit()
            self.logger.info(f"成功删除知识库: kb_id={kb_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除知识库失败: {str(e)}")
            return False
        finally:
            session.close()
    
    # ==================== 店铺-知识库关联 ====================
    
    def assign_knowledge_to_shop(self, shop_id: str, knowledge_id: int, priority: int = 1) -> bool:
        """为店铺分配知识库
        
        Args:
            shop_id: 店铺ID
            knowledge_id: 知识库ID
            priority: 优先级
            
        Returns:
            bool: 是否分配成功
        """
        session = self.get_session()
        try:
            existing = session.query(ShopKnowledge).filter(
                ShopKnowledge.shop_id == shop_id,
                ShopKnowledge.knowledge_id == knowledge_id
            ).first()
            
            if existing:
                existing.priority = priority
                session.commit()
                self.logger.info(f"更新店铺知识库优先级: shop_id={shop_id}, kb_id={knowledge_id}, priority={priority}")
                return True
            
            new_assign = ShopKnowledge(
                shop_id=shop_id,
                knowledge_id=knowledge_id,
                priority=priority
            )
            session.add(new_assign)
            session.commit()
            self.logger.info(f"成功为店铺分配知识库: shop_id={shop_id}, kb_id={knowledge_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"分配知识库失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def remove_knowledge_from_shop(self, shop_id: str, knowledge_id: int) -> bool:
        """移除店铺的知识库
        
        Args:
            shop_id: 店铺ID
            knowledge_id: 知识库ID
            
        Returns:
            bool: 是否移除成功
        """
        session = self.get_session()
        try:
            assign = session.query(ShopKnowledge).filter(
                ShopKnowledge.shop_id == shop_id,
                ShopKnowledge.knowledge_id == knowledge_id
            ).first()
            
            if not assign:
                return False
            
            session.delete(assign)
            session.commit()
            self.logger.info(f"成功移除店铺知识库: shop_id={shop_id}, kb_id={knowledge_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"移除知识库失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_shop_knowledge_bases(self, shop_id: str) -> List[Dict[str, Any]]:
        """获取店铺关联的知识库列表
        
        Args:
            shop_id: 店铺ID
            
        Returns:
            List[Dict]: 知识库列表
        """
        session = self.get_session()
        try:
            assignments = session.query(ShopKnowledge).filter(
                ShopKnowledge.shop_id == shop_id
            ).order_by(ShopKnowledge.priority.desc()).all()
            
            result = []
            for assign in assignments:
                kb = session.query(KnowledgeBase).filter(
                    KnowledgeBase.id == assign.knowledge_id
                ).first()
                if kb:
                    result.append({
                        'id': kb.id,
                        'name': kb.name,
                        'category': kb.category,
                        'format_type': kb.format_type,
                        'priority': assign.priority,
                    })
            
            return result
        except SQLAlchemyError as e:
            self.logger.error(f"获取店铺知识库失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def get_knowledge_base_shops(self, knowledge_id: int) -> List[str]:
        """获取知识库关联的店铺列表
        
        Args:
            knowledge_id: 知识库ID
            
        Returns:
            List[str]: 店铺ID列表
        """
        session = self.get_session()
        try:
            assignments = session.query(ShopKnowledge).filter(
                ShopKnowledge.knowledge_id == knowledge_id
            ).all()
            
            return [a.shop_id for a in assignments]
        except SQLAlchemyError as e:
            self.logger.error(f"获取知识库店铺失败: {str(e)}")
            return []
        finally:
            session.close()
    
    # ==================== 知识库内容管理 ====================
    
    def add_knowledge_content(self, knowledge_id: int, content: str, title: str = None,
                               keywords: str = None, category: str = None, source: str = None) -> bool:
        """添加知识库内容条目
        
        Args:
            knowledge_id: 知识库ID
            title: 标题/问题
            content: 内容/回答
            keywords: 关键词
            category: 内容分类
            source: 来源
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            new_content = KnowledgeContent(
                knowledge_id=knowledge_id,
                title=title,
                content=content,
                keywords=keywords,
                category=category,
                source=source,
                is_active=1
            )
            session.add(new_content)
            session.commit()
            self.logger.info(f"成功添加知识库内容: knowledge_id={knowledge_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加知识库内容失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def batch_add_knowledge_contents(self, contents: List[Dict[str, Any]]) -> int:
        """批量添加知识库内容
        
        Args:
            contents: 内容列表，每项包含knowledge_id, title, content, keywords等
            
        Returns:
            int: 成功添加的数量
        """
        session = self.get_session()
        try:
            count = 0
            for item in contents:
                new_content = KnowledgeContent(
                    knowledge_id=item.get('knowledge_id'),
                    title=item.get('title'),
                    content=item.get('content'),
                    keywords=item.get('keywords'),
                    category=item.get('category'),
                    source=item.get('source'),
                    is_active=1
                )
                session.add(new_content)
                count += 1
            session.commit()
            self.logger.info(f"成功批量添加知识库内容: {count}条")
            return count
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"批量添加知识库内容失败: {str(e)}")
            return 0
        finally:
            session.close()
    
    def search_knowledge_contents(self, query: str, shop_id: str = None, limit: int = 5) -> List[Dict[str, Any]]:
        """搜索知识库内容（关键词匹配）
        
        Args:
            query: 搜索查询
            shop_id: 店铺ID（可选，用于筛选关联的知识库）
            limit: 返回数量限制
            
        Returns:
            List[Dict]: 匹配的知识库内容列表
        """
        session = self.get_session()
        try:
            # 获取店铺关联的知识库ID列表
            knowledge_ids = []
            if shop_id:
                assignments = session.query(ShopKnowledge).filter(
                    ShopKnowledge.shop_id == shop_id
                ).all()
                knowledge_ids = [a.knowledge_id for a in assignments]
            
            # 搜索内容
            query_lower = query.lower()
            query_words = [w for w in query_lower.split() if len(w) > 1]
            results = []
            
            if knowledge_ids:
                contents = session.query(KnowledgeContent).filter(
                    KnowledgeContent.knowledge_id.in_(knowledge_ids),
                    KnowledgeContent.is_active == 1
                ).all()
            else:
                contents = session.query(KnowledgeContent).filter(
                    KnowledgeContent.is_active == 1
                ).all()
            
            for c in contents:
                score = 0
                
                if c.keywords:
                    for kw in c.keywords.split(','):
                        kw = kw.strip().lower()
                        if not kw:
                            continue
                        if kw in query_lower:
                            score += 10
                
                if c.title:
                    title_lower = c.title.lower()
                    if title_lower in query_lower:
                        score += 5
                    elif any(w in title_lower or title_lower in w for w in query_words):
                        score += 4
                
                if score == 0 and c.content and query_words:
                    content_lower = c.content.lower()
                    for w in query_words:
                        if w in content_lower:
                            score += 2
                            break
                
                if score > 0:
                    results.append({
                        'id': c.id,
                        'knowledge_id': c.knowledge_id,
                        'title': c.title,
                        'content': c.content,
                        'keywords': c.keywords,
                        'category': c.category,
                        'score': score
                    })
            
            # 按分数排序
            results.sort(key=lambda x: x['score'], reverse=True)
            
            return results[:limit]
        except SQLAlchemyError as e:
            self.logger.error(f"搜索知识库内容失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def get_knowledge_contents_by_knowledge_id(self, knowledge_id: int) -> List[Dict[str, Any]]:
        """获取知识库的所有内容
        
        Args:
            knowledge_id: 知识库ID
            
        Returns:
            List[Dict]: 内容列表
        """
        session = self.get_session()
        try:
            contents = session.query(KnowledgeContent).filter(
                KnowledgeContent.knowledge_id == knowledge_id,
                KnowledgeContent.is_active == 1
            ).all()
            
            return [{
                'id': c.id,
                'knowledge_id': c.knowledge_id,
                'title': c.title,
                'content': c.content,
                'keywords': c.keywords,
                'category': c.category,
                'source': c.source,
            } for c in contents]
        except SQLAlchemyError as e:
            self.logger.error(f"获取知识库内容失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def delete_knowledge_contents_by_knowledge_id(self, knowledge_id: int) -> int:
        """删除知识库的所有内容
        
        Args:
            knowledge_id: 知识库ID
            
        Returns:
            int: 删除的数量
        """
        session = self.get_session()
        try:
            count = session.query(KnowledgeContent).filter(
                KnowledgeContent.knowledge_id == knowledge_id
            ).delete()
            session.commit()
            self.logger.info(f"成功删除知识库内容: knowledge_id={knowledge_id}, count={count}")
            return count
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除知识库内容失败: {str(e)}")
            return 0
        finally:
            session.close()
    
    def get_channel(self, channel_name: str) -> Optional[Dict[str, Any]]:
        """获取渠道信息
        
        Args:
            channel_name: 渠道名称
            
        Returns:
            Optional[Dict]: 渠道信息或None
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return None
                
            return {
                'id': channel.id,
                'channel_name': channel.channel_name,
                'description': channel.description
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取渠道失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def get_all_channels(self) -> List[Dict[str, Any]]:
        """获取所有渠道
        
        Returns:
            List[Dict]: 渠道列表
        """
        session = self.get_session()
        try:
            channels = session.query(Channel).all()
            return [
                {
                    'id': channel.id,
                    'channel_name': channel.channel_name,
                    'description': channel.description
                }
                for channel in channels
            ]
        except SQLAlchemyError as e:
            self.logger.error(f"获取渠道列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def delete_channel(self, channel_name: str) -> bool:
        """删除渠道
        
        Args:
            channel_name: 渠道名称
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                self.logger.warning(f"渠道 {channel_name} 不存在")
                return False
                
            session.delete(channel)
            session.commit()
            self.logger.info(f"成功删除渠道: {channel_name}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除渠道失败: {str(e)}")
            return False
        finally:
            session.close()
    
    # 店铺相关操作
    def add_shop(self, channel_name: str, shop_id: str, shop_name: str, shop_logo: str, description: str = None) -> bool:
        """添加店铺
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            shop_name: 店铺名称
            shop_logo: 店铺logo
            description: 店铺描述
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            # 获取对应渠道
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                self.logger.error(f"添加店铺失败: 渠道 {channel_name} 不存在")
                return False
            
            # 检查店铺是否已存在
            existing = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if existing:
                self.logger.warning(f"店铺 {shop_id} 已存在于渠道 {channel_name}")
                return False
            
            # 创建新店铺
            shop = Shop(
                channel_id=channel.id,
                shop_id=shop_id,
                shop_name=shop_name,
                shop_logo=shop_logo,
                description=description
            )
            
            session.add(shop)
            session.commit()
            self.logger.info(f"成功添加店铺: {shop_name}({shop_id}) 到渠道 {channel_name}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加店铺失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_shop(self, channel_name: str, shop_id: str) -> Optional[Dict[str, Any]]:
        """获取店铺信息
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            
        Returns:
            Optional[Dict]: 店铺信息或None
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return None
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return None
                
            return {
                'id': shop.id,
                'channel_id': shop.channel_id,
                'channel_name': channel_name,
                'shop_id': shop.shop_id,
                'shop_name': shop.shop_name,
                'shop_logo': shop.shop_logo,
                'description': shop.description,
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取店铺失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def get_shops_by_channel(self, channel_name: str) -> List[Dict[str, Any]]:
        """获取指定渠道下的所有店铺
        
        Args:
            channel_name: 渠道名称
            
        Returns:
            List[Dict]: 店铺列表
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return []
                
            shops = session.query(Shop).filter(Shop.channel_id == channel.id).all()
            return [
                {
                    'id': shop.id,
                    'channel_id': shop.channel_id,
                    'channel_name': channel_name,
                    'shop_id': shop.shop_id,
                    'shop_name': shop.shop_name,
                    'shop_logo': shop.shop_logo,
                    'description': shop.description
                }
                for shop in shops
            ]
        except SQLAlchemyError as e:
            self.logger.error(f"获取店铺列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def update_shop_info(self, channel_name: str, shop_id: str, shop_name: str = None, shop_logo: str = None, description: str = None) -> bool:
        """更新店铺信息
        
        Args:
            channel_name: 渠道名称
            shop_id: 新的店铺ID
            shop_name: 新的店铺名称
            shop_logo: 新的店铺logo
            description: 新的店铺描述
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return False
            
            if shop_id is not None:
                shop.shop_id = shop_id
            if shop_name is not None:
                shop.shop_name = shop_name
            if shop_logo is not None:
                shop.shop_logo = shop_logo
            if description is not None:
                shop.description = description
                
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新店铺信息失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def delete_shop(self, channel_name: str, shop_id: str) -> bool:
        """删除店铺
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return False
                
            session.delete(shop)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除店铺失败: {str(e)}")
            return False
        finally:
            session.close()

    # 账号相关操作
    def add_account(self, channel_name: str, shop_id: str, user_id: str, username: str, password: str, cookies: str = None) -> bool:
        """添加账号
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
            username: 登录用户名
            password: 登录密码
            cookies: cookies JSON字符串
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            # 获取对应店铺
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                self.logger.error(f"添加账号失败: 渠道 {channel_name} 不存在")
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                self.logger.error(f"添加账号失败: 店铺 {shop_id} 不存在")
                return False
            
            # 检查账号是否已存在
            existing = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.username == username
            ).first()
            
            if existing:
                self.logger.warning(f"账号 {username} 已存在于店铺 {shop_id}")
                return False
            
            # 创建新账号
            account = Account(
                shop_id=shop.id,
                user_id=user_id,
                username=username,
                password=password,
                cookies=cookies,
                status=None
            )
            
            session.add(account)
            session.commit()
            self.logger.info(f"成功添加账号: {username} 到店铺 {shop_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加账号失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_account(self, channel_name: str, shop_id: str,user_id: str) -> Optional[Dict[str, Any]]:
        """获取账号信息
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
        Returns:
            Optional[Dict]: 账号信息或None
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                self.logger.warning(f"未找到渠道: {channel_name}")
                return None
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                self.logger.warning(f"未找到店铺: {shop_id} (渠道: {channel_name})")
                return None
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.user_id == user_id
            ).first()
            
            if not account:
                self.logger.warning(f"未找到账户: {user_id} (店铺 ID: {shop_id})")
                return None
                
            return {
                'id': account.id,
                'shop_id': account.shop_id,
                'user_id': account.user_id,
                'username': account.username,
                'password': account.password,
                'cookies': account.cookies,
                'status': account.status
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取账号失败: {str(e)}")
            return None
        finally:
            session.close()

    def get_account_by_shop_and_username(self, channel_name: str, shop_id: str, username: str) -> Optional[Dict[str, Any]]:
        """通过店铺ID和用户名获取账号信息
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            username: 登录用户名
        Returns:
            Optional[Dict]: 账号信息或None
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return None
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return None
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.username == username
            ).first()
            
            if not account:
                return None
                
            return {
                'id': account.id,
                'shop_id': shop.shop_id,
                'user_id': account.user_id,
                'username': account.username,
                'password': account.password,
                'cookies': account.cookies,
                'status': account.status
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取账号失败: {str(e)}")
            return None
        finally:
            session.close()

    def get_account_by_username(self, channel_name: str, shop_id: str, username: str) -> Optional[Dict[str, Any]]:
        """通过用户名获取账号信息（兼容方法）
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            username: 登录用户名
        Returns:
            Optional[Dict]: 账号信息或None
        """
        return self.get_account_by_shop_and_username(channel_name, shop_id, username)
    
    def update_account_info(self, channel_name: str, shop_id: str, user_id: str, username: Optional[str] = None, password: Optional[str] = None, cookies: Optional[str] = None, status: Optional[int] = None) -> bool:
        """更新账号信息
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
            username: 登录用户名
            password: 登录密码
            cookies: cookies JSON字符串
            status: 账号状态
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                self.logger.error(f"更新账号失败: 渠道 {channel_name} 不存在")
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                self.logger.error(f"更新账号失败: 店铺 {shop_id} 不存在于渠道 {channel_name}")
                return False
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.user_id == user_id
            ).first()
            
            if not account:
                self.logger.error(f"更新账号失败: 账号 {user_id} 不存在于店铺 {shop_id}")
                return False
                
            # 更新账号信息
            if username is not None:
                account.username = username
            if password is not None:
                account.password = password
            if cookies is not None:
                account.cookies = cookies
            if status is not None:
                account.status = status

            session.commit()
            self.logger.info(f"成功更新账号信息: {username} (用户ID: {user_id})")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新账号信息失败: {str(e)}")
            return False
        finally:
            session.close()
                

    def get_accounts_by_shop(self, channel_name: str, shop_id: str) -> List[Dict[str, Any]]:
        """获取指定店铺下的所有账号
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            
        Returns:
            List[Dict]: 账号列表
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return []
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return []
                
            accounts = session.query(Account).filter(Account.shop_id == shop.id).all()
            return [
                {
                    'id': account.id,
                    'shop_id': account.shop_id,
                    'user_id': account.user_id,
                    'username': account.username,
                    'password': account.password,
                    'cookies': account.cookies,
                    'status': account.status
                }
                for account in accounts
            ]
        except SQLAlchemyError as e:
            self.logger.error(f"获取账号列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def update_account_status(self, channel_name: str, shop_id: str, user_id: str, status: int) -> bool:
        """更新账号状态
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
            status: 状态值 (0-未验证, 1-正常, 2-异常)
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return False
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.user_id == user_id
            ).first()
            
            if not account:
                return False
                
            account.status = status
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新账号状态失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def update_account_cookies(self, channel_name: str, shop_id: str, user_id: str, cookies: str) -> bool:
        """更新账号cookies
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
            cookies: cookies JSON字符串
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return False
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.user_id == user_id
            ).first()
            
            if not account:
                return False
                
            account.cookies = cookies
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新账号cookies失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def delete_account(self, channel_name: str, shop_id: str, user_id: str) -> bool:
        """删除账号
        
        Args:
            channel_name: 渠道名称
            shop_id: 店铺ID
            user_id: 用户ID
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            channel = session.query(Channel).filter(Channel.channel_name == channel_name).first()
            if not channel:
                return False
                
            shop = session.query(Shop).filter(
                Shop.channel_id == channel.id,
                Shop.shop_id == shop_id
            ).first()
            
            if not shop:
                return False
                
            account = session.query(Account).filter(
                Account.shop_id == shop.id,
                Account.user_id == user_id
            ).first()
            
            if not account:
                return False
                
            session.delete(account)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除账号失败: {str(e)}")
            return False
        finally:
            session.close()

    # 关键词相关操作
    def add_keyword(self, keyword: str) -> bool:
        """添加关键词
        
        Args:
            keyword: 关键词
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            # 检查关键词是否已存在
            existing = session.query(Keyword).filter(Keyword.keyword == keyword).first()
            if existing:
                self.logger.warning(f"关键词 {keyword} 已存在")
                return False
                
            # 创建新关键词
            keyword_obj = Keyword(keyword=keyword)
            session.add(keyword_obj)
            session.commit()
            self.logger.info(f"成功添加关键词: {keyword}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加关键词失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_keyword(self, keyword: str) -> Optional[Dict[str, Any]]:
        """获取关键词信息
        
        Args:
            keyword: 关键词
            
        Returns:
            Optional[Dict]: 关键词信息或None
        """
        session = self.get_session()
        try:
            keyword_obj = session.query(Keyword).filter(Keyword.keyword == keyword).first()
            if not keyword_obj:
                return None
                
            return {
                'id': keyword_obj.id,
                'keyword': keyword_obj.keyword
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取关键词失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def get_all_keywords(self) -> List[Dict[str, Any]]:
        """获取所有关键词
        
        Returns:
            List[Dict]: 关键词列表
        """
        session = self.get_session()
        try:
            keywords = session.query(Keyword).all()
            return [
                {
                    'id': keyword.id,
                    'keyword': keyword.keyword
                }
                for keyword in keywords
            ]
        except SQLAlchemyError as e:
            self.logger.error(f"获取关键词列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def update_keyword(self, old_keyword: str, new_keyword: str) -> bool:
        """更新关键词
        
        Args:
            old_keyword: 原关键词
            new_keyword: 新关键词
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            # 检查原关键词是否存在
            keyword_obj = session.query(Keyword).filter(Keyword.keyword == old_keyword).first()
            if not keyword_obj:
                self.logger.warning(f"关键词 {old_keyword} 不存在")
                return False
            
            # 检查新关键词是否已存在（如果不是同一个关键词）
            if old_keyword != new_keyword:
                existing = session.query(Keyword).filter(Keyword.keyword == new_keyword).first()
                if existing:
                    self.logger.warning(f"关键词 {new_keyword} 已存在")
                    return False
                    
            # 更新关键词
            keyword_obj.keyword = new_keyword
            session.commit()
            self.logger.info(f"成功更新关键词: {old_keyword} -> {new_keyword}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新关键词失败: {str(e)}")
            return False
        finally:
            session.close()

    def delete_keyword(self, keyword: str) -> bool:
        """删除关键词
        
        Args:
            keyword: 关键词
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            keyword_obj = session.query(Keyword).filter(Keyword.keyword == keyword).first()
            if not keyword_obj:
                self.logger.warning(f"关键词 {keyword} 不存在")
                return False
                
            session.delete(keyword_obj)
            session.commit()
            self.logger.info(f"成功删除关键词: {keyword}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除关键词失败: {str(e)}")
            return False
        finally:
            session.close()

    # ==================== 违禁词管理 ====================
    
    def get_all_prohibited_words(self) -> list:
        """获取所有违禁词
        
        Returns:
            list: 违禁词列表，每个元素是包含 'word' 键的字典
        """
        session = self.get_session()
        try:
            prohibited_words = session.query(ProhibitedWord).all()
            return [{"word": pw.word} for pw in prohibited_words]
        except SQLAlchemyError as e:
            self.logger.error(f"获取违禁词列表失败: {str(e)}")
            return []
        finally:
            session.close()

    def add_prohibited_word(self, word: str) -> bool:
        """添加违禁词
        
        Args:
            word: 违禁词
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            # 检查是否已存在
            existing = session.query(ProhibitedWord).filter(ProhibitedWord.word == word).first()
            if existing:
                self.logger.warning(f"违禁词 {word} 已存在")
                return False
            
            # 创建新违禁词
            new_word = ProhibitedWord(
                word=word,
                category="custom",
                severity="medium"
            )
            session.add(new_word)
            session.commit()
            self.logger.info(f"成功添加违禁词: {word}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加违禁词失败: {str(e)}")
            return False
        finally:
            session.close()

    def delete_prohibited_word(self, word: str) -> bool:
        """删除违禁词
        
        Args:
            word: 违禁词
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            pw_obj = session.query(ProhibitedWord).filter(ProhibitedWord.word == word).first()
            if not pw_obj:
                self.logger.warning(f"违禁词 {word} 不存在")
                return False
                
            session.delete(pw_obj)
            session.commit()
            self.logger.info(f"成功删除违禁词: {word}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除违禁词失败: {str(e)}")
            return False
        finally:
            session.close()

    def update_prohibited_word(self, old_word: str, new_word: str) -> bool:
        """更新违禁词
        
        Args:
            old_word: 原违禁词
            new_word: 新违禁词
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            # 检查原违禁词是否存在
            pw_obj = session.query(ProhibitedWord).filter(ProhibitedWord.word == old_word).first()
            if not pw_obj:
                self.logger.warning(f"违禁词 {old_word} 不存在")
                return False
            
            # 检查新违禁词是否已存在
            if old_word != new_word:
                existing = session.query(ProhibitedWord).filter(ProhibitedWord.word == new_word).first()
                if existing:
                    self.logger.warning(f"违禁词 {new_word} 已存在")
                    return False
                    
            # 更新违禁词
            pw_obj.word = new_word
            session.commit()
            self.logger.info(f"成功更新违禁词: {old_word} -> {new_word}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新违禁词失败: {str(e)}")
            return False
        finally:
            session.close()

    # ==================== 人工回复会话管理 ====================
    
    def create_manual_reply_session(self, shop_id: str, user_id: str, from_uid: str, 
                                     consumer_name: str = None, trigger_reason: str = None,
                                     trigger_content: str = None, shop_name: str = None) -> bool:
        """创建人工回复会话
        
        Args:
            shop_id: 店铺ID
            user_id: 用户ID
            from_uid: 消费者UID
            consumer_name: 消费者名称
            trigger_reason: 触发人工回复的原因
            trigger_content: 触发人工回复的消息内容
            shop_name: 店铺名称
            
        Returns:
            bool: 是否创建成功
        """
        session = self.get_session()
        try:
            existing = session.query(ManualReplySession).filter(
                ManualReplySession.shop_id == shop_id,
                ManualReplySession.from_uid == from_uid,
                ManualReplySession.status.in_([0, 1])
            ).first()
            
            if existing:
                self.logger.info(f"人工回复会话已存在: shop_id={shop_id}, shop_name={shop_name}, from_uid={from_uid}")
                return True
            
            new_session = ManualReplySession(
                shop_id=shop_id,
                shop_name=shop_name,
                user_id=user_id,
                from_uid=from_uid,
                consumer_name=consumer_name,
                trigger_reason=trigger_reason,
                trigger_content=trigger_content,
                status=0
            )
            session.add(new_session)
            session.commit()
            self.logger.info(f"成功创建人工回复会话: shop_id={shop_id}, shop_name={shop_name}, from_uid={from_uid}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"创建人工回复会话失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_pending_manual_reply_sessions(self, shop_id: str = None) -> List[Dict[str, Any]]:
        """获取待处理的人工回复会话（包括待处理和正在处理）
        
        Args:
            shop_id: 店铺ID（可选，不传则获取所有）
            
        Returns:
            List[Dict]: 待处理的人工回复会话列表
        """
        session = self.get_session()
        try:
            query = session.query(ManualReplySession).filter(
                ManualReplySession.status.in_([0, 1])
            )
            
            if shop_id:
                query = query.filter(ManualReplySession.shop_id == shop_id)
            
            sessions = query.order_by(ManualReplySession.created_at.desc()).all()
            
            return [{
                'id': s.id,
                'shop_id': s.shop_id,
                'shop_name': s.shop_name,
                'user_id': s.user_id,
                'from_uid': s.from_uid,
                'consumer_name': s.consumer_name,
                'trigger_reason': s.trigger_reason,
                'trigger_content': s.trigger_content,
                'status': s.status,
                'created_at': s.created_at.isoformat() if s.created_at else None,
            } for s in sessions]
        except SQLAlchemyError as e:
            self.logger.error(f"获取待处理人工回复会话失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def get_active_manual_reply_session(self, shop_id: str, from_uid: str) -> Optional[Dict[str, Any]]:
        """检查是否存在活跃的人工回复会话
        
        Args:
            shop_id: 店铺ID
            from_uid: 消费者UID
            
        Returns:
            Optional[Dict]: 活跃的人工回复会话或None
        """
        session = self.get_session()
        try:
            active = session.query(ManualReplySession).filter(
                ManualReplySession.shop_id == shop_id,
                ManualReplySession.from_uid == from_uid,
                ManualReplySession.status.in_([0, 1])
            ).first()
            
            if active:
                return {
                    'id': active.id,
                    'shop_id': active.shop_id,
                    'shop_name': active.shop_name,
                    'status': active.status,
                    'trigger_reason': active.trigger_reason,
                }
            return None
        except SQLAlchemyError as e:
            self.logger.error(f"检查人工回复会话失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def start_manual_reply(self, session_id: int) -> bool:
        """开始人工回复（状态从待处理变为正在处理）
        
        Args:
            session_id: 会话ID
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            mrs = session.query(ManualReplySession).filter(
                ManualReplySession.id == session_id
            ).first()
            
            if not mrs:
                return False
            
            mrs.status = 1
            session.commit()
            self.logger.info(f"开始人工回复: session_id={session_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"开始人工回复失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def complete_manual_reply(self, session_id: int) -> bool:
        """完成人工回复

        Args:
            session_id: 会话ID

        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            from datetime import datetime

            mrs = session.query(ManualReplySession).filter(
                ManualReplySession.id == session_id
            ).first()

            if not mrs:
                return False

            mrs.status = 2
            mrs.completed_at = datetime.now()
            session.commit()
            self.logger.info(f"完成人工回复: session_id={session_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"完成人工回复失败: {str(e)}")
            return False
        finally:
            session.close()

    def complete_manual_reply_sessions(self, shop_id: str = None, status: int = 2) -> int:
        """批量完成人工回复会话（按店铺ID）

        Args:
            shop_id: 店铺ID，为空则清除所有
            status: 设置的目标状态，默认2=已完成

        Returns:
            int: 更新的记录数
        """
        session = self.get_session()
        try:
            from datetime import datetime
            query = session.query(ManualReplySession).filter(
                ManualReplySession.status.in_([0, 1])
            )
            if shop_id:
                query = query.filter(ManualReplySession.shop_id == shop_id)
            rows = query.update({
                ManualReplySession.status: status,
                ManualReplySession.completed_at: datetime.now(),
            }, synchronize_session='fetch')
            session.commit()
            self.logger.info(f"批量完成人工回复: shop_id={shop_id}, 更新数={rows}")
            return rows
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"批量完成人工回复失败: {str(e)}")
            return 0
        finally:
            session.close()

    # ==================== 特殊用户管理 ====================
    
    def add_special_user(self, shop_id: str, from_uid: str, consumer_name: str = None,
                          tag_type: str = "白嫖用户", reply_action: str = "🌹🌹🌹",
                          note: str = None) -> bool:
        """添加特殊用户标记
        
        Args:
            shop_id: 店铺ID
            from_uid: 消费者UID
            consumer_name: 消费者名称
            tag_type: 标记类型
            reply_action: 自动回复内容
            note: 备注说明
            
        Returns:
            bool: 是否添加成功
        """
        session = self.get_session()
        try:
            existing = session.query(SpecialUser).filter(
                SpecialUser.shop_id == shop_id,
                SpecialUser.from_uid == from_uid
            ).first()
            
            if existing:
                self.logger.warning(f"特殊用户已存在: shop_id={shop_id}, from_uid={from_uid}")
                return False
            
            new_user = SpecialUser(
                shop_id=shop_id,
                from_uid=from_uid,
                consumer_name=consumer_name,
                tag_type=tag_type,
                reply_action=reply_action,
                note=note,
                is_active=1
            )
            session.add(new_user)
            session.commit()
            self.logger.info(f"成功添加特殊用户: shop_id={shop_id}, from_uid={from_uid}, tag_type={tag_type}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"添加特殊用户失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def get_special_user(self, shop_id: str, from_uid: str) -> Optional[Dict[str, Any]]:
        """获取特殊用户信息
        
        Args:
            shop_id: 店铺ID
            from_uid: 消费者UID
            
        Returns:
            Optional[Dict]: 特殊用户信息或None
        """
        session = self.get_session()
        try:
            user = session.query(SpecialUser).filter(
                SpecialUser.shop_id == shop_id,
                SpecialUser.from_uid == from_uid,
                SpecialUser.is_active == 1
            ).first()
            
            if not user:
                return None
            
            return {
                'id': user.id,
                'shop_id': user.shop_id,
                'from_uid': user.from_uid,
                'consumer_name': user.consumer_name,
                'tag_type': user.tag_type,
                'reply_action': user.reply_action,
                'is_active': user.is_active,
                'note': user.note,
                'created_at': user.created_at.isoformat() if user.created_at else None,
            }
        except SQLAlchemyError as e:
            self.logger.error(f"获取特殊用户失败: {str(e)}")
            return None
        finally:
            session.close()
    
    def get_all_special_users(self, shop_id: str = None) -> List[Dict[str, Any]]:
        """获取所有特殊用户
        
        Args:
            shop_id: 店铺ID（可选）
            
        Returns:
            List[Dict]: 特殊用户列表
        """
        session = self.get_session()
        try:
            query = session.query(SpecialUser).filter(SpecialUser.is_active == 1)
            
            if shop_id:
                query = query.filter(SpecialUser.shop_id == shop_id)
            
            users = query.order_by(SpecialUser.created_at.desc()).all()
            
            return [{
                'id': u.id,
                'shop_id': u.shop_id,
                'from_uid': u.from_uid,
                'consumer_name': u.consumer_name,
                'tag_type': u.tag_type,
                'reply_action': u.reply_action,
                'is_active': u.is_active,
                'note': u.note,
                'created_at': u.created_at.isoformat() if u.created_at else None,
            } for u in users]
        except SQLAlchemyError as e:
            self.logger.error(f"获取特殊用户列表失败: {str(e)}")
            return []
        finally:
            session.close()
    
    def update_special_user(self, user_id: int, tag_type: str = None, reply_action: str = None,
                             note: str = None, is_active: int = None) -> bool:
        """更新特殊用户信息
        
        Args:
            user_id: 用户ID
            tag_type: 标记类型
            reply_action: 自动回复内容
            note: 备注说明
            is_active: 是否启用
            
        Returns:
            bool: 是否更新成功
        """
        session = self.get_session()
        try:
            user = session.query(SpecialUser).filter(SpecialUser.id == user_id).first()
            
            if not user:
                return False
            
            if tag_type is not None:
                user.tag_type = tag_type
            if reply_action is not None:
                user.reply_action = reply_action
            if note is not None:
                user.note = note
            if is_active is not None:
                user.is_active = is_active
            
            session.commit()
            self.logger.info(f"成功更新特殊用户: user_id={user_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"更新特殊用户失败: {str(e)}")
            return False
        finally:
            session.close()
    
    def delete_special_user(self, user_id: int) -> bool:
        """删除特殊用户标记
        
        Args:
            user_id: 用户ID
            
        Returns:
            bool: 是否删除成功
        """
        session = self.get_session()
        try:
            user = session.query(SpecialUser).filter(SpecialUser.id == user_id).first()
            
            if not user:
                return False
            
            session.delete(user)
            session.commit()
            self.logger.info(f"成功删除特殊用户: user_id={user_id}")
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"删除特殊用户失败: {str(e)}")
            return False
        finally:
            session.close()

    def log_product_recommend(self, shop_id: str, user_id: str, from_uid: str,
                               shop_name: str = None, consumer_message: str = None,
                               status: str = "success", products_count: int = 0,
                               recommended_count: int = 0, top_product_name: str = None,
                               top_product_id: str = None, current_season: str = None,
                               error_type: str = None, error_message: str = None,
                               manual_reply_triggered: bool = False,
                               processing_time_ms: int = None) -> bool:
        """记录商品推荐处理日志"""
        session = self.get_session()
        try:
            log = ProductRecommendLog(
                shop_id=shop_id,
                shop_name=shop_name,
                user_id=user_id,
                from_uid=from_uid,
                consumer_message=consumer_message[:500] if consumer_message else None,
                status=status,
                products_count=products_count,
                recommended_count=recommended_count,
                top_product_name=top_product_name,
                top_product_id=top_product_id,
                current_season=current_season,
                error_type=error_type,
                error_message=error_message[:500] if error_message else None,
                manual_reply_triggered=1 if manual_reply_triggered else 0,
                processing_time_ms=processing_time_ms,
            )
            session.add(log)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"记录商品推荐日志失败: {str(e)}")
            return False
        finally:
            session.close()

    def get_product_recommend_logs(self, shop_id: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        """获取商品推荐日志列表"""
        session = self.get_session()
        try:
            query = session.query(ProductRecommendLog)
            if shop_id:
                query = query.filter(ProductRecommendLog.shop_id == shop_id)
            logs = query.order_by(ProductRecommendLog.created_at.desc()).limit(limit).all()
            return [{
                'id': l.id,
                'shop_id': l.shop_id,
                'shop_name': l.shop_name,
                'user_id': l.user_id,
                'from_uid': l.from_uid,
                'consumer_message': l.consumer_message,
                'status': l.status,
                'products_count': l.products_count,
                'recommended_count': l.recommended_count,
                'top_product_name': l.top_product_name,
                'top_product_id': l.top_product_id,
                'current_season': l.current_season,
                'error_type': l.error_type,
                'error_message': l.error_message,
                'manual_reply_triggered': l.manual_reply_triggered,
                'processing_time_ms': l.processing_time_ms,
                'created_at': l.created_at.isoformat() if l.created_at else None,
            } for l in logs]
        except SQLAlchemyError as e:
            self.logger.error(f"获取商品推荐日志失败: {str(e)}")
            return []
        finally:
            session.close()

_db_instance = None

def get_db_manager() -> "DatabaseManager":
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseManager()
    return _db_instance

class _LazyDBProxy:
    def __getattr__(self, name):
        return getattr(get_db_manager(), name)

db_manager = _LazyDBProxy()
