# 深圳宠物友好地图 - 数据源技术验证

## 快速运行

```powershell
cd g:\MyProject\pet-map-validation
pip install -r requirements.txt

# 必须：高德 Web 服务 Key
$env:AMAP_KEY = "你的高德Key"

# 可选：腾讯位置服务 Key
$env:TENCENT_KEY = "你的腾讯Key"

python validate_data_sources.py
```

报告输出：`validation_report.json`

## 你需要提供什么

| 优先级 | 内容 | 用途 |
|--------|------|------|
| P0 | **高德开放平台 Web 服务 Key** | 公园 POI、关键词搜索、政府名单地理编码 |
| P1 | 目标城市确认（深圳）及首批区域（如南山/福田） | 限定采集范围 |
| P2 | 腾讯位置服务 Key（可选） | 双源交叉验证 |
| P3 | 是否有个体户/企业主体（后期） | 小程序地图类目、商业 API 授权 |

Key 申请：
- 高德：https://lbs.amap.com/ → 应用管理 → 创建应用 → 添加 Key（服务平台选「Web服务」）
- 腾讯：https://lbs.qq.com/ → 应用管理 → 创建 Key（启用 WebServiceAPI）

**请勿把 Key 提交到 Git 仓库。**

## 已完成的探测结论（无 Key 情况下）

详见对话中的完整报告。摘要：

- 政府页（市场监管局）：可访问，能提取统计口径（11 公园 / 50 商场 / 1000 餐饮）
- 政府页（城管局宠物公园名单）：本环境 SSL 异常，建议本机重试或使用新闻镜像
- 大众点评：简单 HTTP 无法拿到店铺列表（反爬/需登录）
- 小红书：SSR 页面 `feeds` 为空，需登录态 API，不适合裸爬
- 高德/腾讯 API：待你提供 Key 后完成验证
