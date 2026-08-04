from ..base_request import BaseRequest


class ProductManager(BaseRequest):
    """
    拼多多商品管理API
    提供商品列表查询和商品详情获取功能
    """

    def __init__(self, shop_id: str = None, user_id: str = None, cookies=None):
        """
        初始化商品管理器

        Args:
            shop_id: 店铺ID，用于从数据库获取cookies
            user_id: 用户ID，用于从数据库获取cookies
            cookies: 登录cookies，如果直接传入则不需要从数据库获取
        """
        super().__init__(shop_id=shop_id, user_id=user_id)
        if cookies:
            self.update_cookies(cookies)

    def get_product_list(self, page=1, size=10, filter_status=None):
        """
        获取店铺商品列表（只获取当前店铺的在售商品）

        Args:
            page (int): 页码，默认1
            size (int): 每页数量，默认10
            filter_status (int): 商品状态过滤，默认只获取在售商品
                - 1: 在售
                - 2: 已下架
                - None: 获取所有

        Returns:
            dict: 商品列表结果，格式如下：
                {
                    "success": True/False,
                    "products": [
                        {
                            "goods_id": int,
                            "goods_name": str,
                            "thumb_url": str,
                            "price": float,
                            "sold_quantity": int,
                            "goods_type": int,
                            "tag": str,
                            "status": int,  # 商品状态：1=在售，2=下架
                            "quantity": int,  # 库存
                        },
                        ...
                    ],
                    "total": int,
                    "page": int,
                    "error_msg": str
                }
        """
        if not self.cookies:
            self.logger.error("cookies为空，无法获取商品列表")
            return {
                "success": False,
                "error_msg": "店铺登录状态已过期，请重新登录",
                "products": [],
                "total": 0,
                "page": page
            }

        url = "https://mms.pinduoduo.com/glide/v2/mms/query/commit/on_shop/list"

        data = {
            "pageNumber": page,
            "pageSize": size,
            "goodsStatus": filter_status if filter_status else 1,
        }

        anti_content = self.cookies.get('anti_content') or self.cookies.get('anti-content', '')
        if not anti_content:
            self.logger.warning("cookies中缺少anti_content，可能导致请求失败")
        
        headers = {
            "accept": "application/json, text/plain, */*",
            "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
            "anti-content": anti_content,
            "content-type": "application/json;charset=UTF-8",
            "origin": "https://mms.pinduoduo.com",
            "priority": "u=1, i",
            "referer": "https://mms.pinduoduo.com/goods.html",
            "sec-ch-ua": '"Chromium";v="146", "Not-A.Brand";v="24", "Google Chrome";v="146"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
        }

        self.logger.debug(f"请求商品列表: page={page}, size={size}, filter_status={filter_status}")
        result = self.post(url, json_data=data, headers=headers)

        if result is None:
            self.logger.error("API请求返回None，可能网络错误或cookies无效")
            return {
                "success": False,
                "error_msg": "网络请求失败，请检查店铺登录状态",
                "products": [],
                "total": 0,
                "page": page
            }

        if result.get("success") == True:
            products_data = self._parse_product_list(result)
            filtered_products = self._filter_valid_products(products_data.get("products", []))
            self.logger.info(f"成功获取商品列表: 共{len(filtered_products)}个有效商品")
            return {
                "success": True,
                "products": filtered_products,
                "total": len(filtered_products),
                "page": page
            }
        else:
            error_msg = result.get('errorMsg') or result.get('error_msg') or "获取商品列表失败"
            error_code = result.get('error_code', '')
            self.logger.error(f"获取商品列表失败: error_code={error_code}, error_msg={error_msg}")
            return {
                "success": False,
                "error_msg": error_msg,
                "products": [],
                "total": 0,
                "page": page
            }
    
    def _filter_valid_products(self, products):
        """
        过滤有效的商品（在售且有库存）
        
        Args:
            products: 商品列表
            
        Returns:
            list: 过滤后的有效商品列表
        """
        valid_products = []
        for product in products:
            # 检查商品状态（1=在售）
            status = product.get("goods_type", 1)
            # 检查库存
            quantity = product.get("quantity", 0)
            
            # 只保留在售且有库存的商品
            if status == 1 and quantity > 0:
                valid_products.append(product)
            else:
                self.logger.debug(f"过滤商品: {product.get('goods_name')} (status={status}, quantity={quantity})")
        
        return valid_products

    def get_product_detail(self, goods_id):
        """
        根据商品ID获取商品详细信息

        Args:
            goods_id (int): 商品ID

        Returns:
            dict: 商品详情结果，格式如下：
                {
                    "success": True/False,
                    "product_info": {
                        "goods_id": int,
                        "goods_name": str,
                        "specifications": str/dict,
                        "price": float,
                        "description": str,
                        # TODO: 根据实际API响应添加更多字段
                    },
                    "error_msg": str  # 仅在失败时包含
                }
        """
        if not goods_id:
            self.logger.error("商品ID不能为空")
            return {"success": False, "error_msg": "商品ID不能为空"}

        # 构建请求URL
        url = "https://mms.pinduoduo.com/glide/v2/mms/query/commit/on_shop/detail"

        # 构建请求数据
        data = {"goods_id": goods_id}

        # TODO: 添加必要的headers，特别是anti-content
        # headers = {
        #     "anti-content": "需要动态获取anti-content值",
        # }

        # 发起请求
        result = self.post(url, json_data=data)

        if result and result.get("success") == True:
            # 解析商品详细信息
            product_info = self._parse_product_detail(result)
            return {
                "success": True,
                "product_info": product_info
            }
        else:
            error_msg = result.get('errorMsg') if result else "获取商品详情失败"
            self.logger.error(f"获取商品详情失败 (goods_id={goods_id}): {error_msg}")
            return {
                "success": False,
                "error_msg": error_msg
            }

    def _parse_product_list(self, response_data):
        """
        解析商品列表响应数据（店铺自有商品）

        Args:
            response_data (dict): API响应数据

        Returns:
            dict: 解析后的商品列表数据
        """
        try:
            result_data = response_data.get('result', {})
            # 店铺商品列表API返回的数据在 goodsList 字段中
            goods_list = result_data.get('goodsList', [])
            
            # 如果没有goodsList，尝试其他字段名
            if not goods_list:
                goods_list = result_data.get('onSaleGoods', [])
            if not goods_list:
                goods_list = result_data.get('list', [])

            products = []
            for goods in goods_list:
                # 价格处理
                min_price = goods.get('minOnSaleGroupPrice') or goods.get('minPrice')
                max_price = goods.get('maxOnSaleGroupPrice') or goods.get('maxPrice')
                if min_price and max_price and min_price != max_price:
                    price_str = f"{min_price/100:.2f}-{max_price/100:.2f}"
                elif min_price:
                    price_str = f"{min_price/100:.2f}"
                else:
                    price_str = goods.get('price', '')

                # 商品状态
                goods_status = goods.get('goodsStatus', 1)  # 1=在售，2=下架
                
                # 商品标签
                goods_tag = goods.get('goodsTag', {})
                marketing_tags = goods_tag.get('marketingTags', [])
                tag_str = ', '.join(marketing_tags) if marketing_tags else ''

                product = {
                    "goods_id": goods.get('goodsId') or goods.get('goods_id'),
                    "goods_name": goods.get('goodsName') or goods.get('goods_name', ''),
                    "thumb_url": goods.get('thumbUrl') or goods.get('thumb_url', ''),
                    "price": price_str,
                    "price_min": min_price,
                    "price_max": max_price,
                    "sold_quantity": goods.get('soldQuantity') or goods.get('sold_quantity', 0),
                    "sold_quantity_30d": goods.get('soldQuantity30d') or goods.get('sold_quantity_30d', 0),
                    "quantity": goods.get('quantity') or goods.get('stockNum', 0),  # 库存
                    "goods_type": goods_status,  # 商品状态
                    "is_spike": goods.get('isSpike', False),
                    "support_customize": goods.get('supportCustomize', False),
                    "goods_url": goods.get('goodsUrl', ''),
                    "tag": tag_str,
                }
                products.append(product)

            return {
                "products": products,
                "total": result_data.get('total', len(products))
            }

        except Exception as e:
            self.logger.error(f"解析商品列表失败: {str(e)}")
            return {
                "products": [],
                "total": 0
            }

    def _parse_product_detail(self, response_data):
        """
        解析商品详情响应数据

        Args:
            response_data (dict): API响应数据

        Returns:
            dict: 解析后的商品详情
        """
        try:
            result_data = response_data.get('result', {})

            # 提取规格信息
            specifications = []
            skus = result_data.get('skus', [])

            if skus:
                for sku in skus:
                    # 获取规格组合信息
                    specs = sku.get('spec', [])
                    if specs:
                        spec_text = []
                        for spec_item in specs:
                            parent_name = spec_item.get('parent_name', '')
                            spec_name = spec_item.get('spec_name', '')
                            if parent_name and spec_name:
                                spec_text.append(f"{parent_name}: {spec_name}")
                            elif spec_name:
                                spec_text.append(spec_name)

                        if spec_text:
                            specifications.append(" | ".join(spec_text))

            # 提取分类信息作为规格补充
            cats = result_data.get('cats', [])
            if cats and isinstance(cats, list):
                # 过滤掉空值并组合分类信息
                valid_cats = [cat for cat in cats if cat]
                if valid_cats:
                    specifications.append(f"商品分类: {' > '.join(valid_cats)}")

            product_info = {
                "goods_id": result_data.get('goods_id'),
                "goods_name": result_data.get('goods_name', ''),
                "specifications": specifications[:20]  # 最多显示20个规格信息
            }

            return product_info

        except Exception as e:
            self.logger.error(f"解析商品详情失败: {str(e)}")
            return {
                "goods_id": None,
                "goods_name": "解析失败",
                "specifications": []
            }