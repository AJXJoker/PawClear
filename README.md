# 爪门清 PawClear

> 进门事儿，爪门清 — 深圳宠物友好白名单

城市级宠物友好生活地图：帮铲屎官在出门前快速判断「哪里真的能带毛孩子进去」。

## 仓库结构

```
PawClear/
├── product-design/       产品设计文档（HTML）与交互原型
├── pet-map-validation/   数据源技术验证脚本与南山样本数据
└── README.md
```

## 产品设计文档

浏览器打开：

```
product-design/index.html
```

包含：项目背景、PRD、功能模块、UI 规范、地图优先原型等。

## 数据验证

```powershell
cd pet-map-validation
pip install -r requirements.txt
$env:AMAP_KEY = "你的高德Key"   # 勿提交到 Git
python validate_data_sources.py
python fetch_nanshan_sample.py
```

## 技术栈（规划）

- 微信小程序 + 微信云开发
- 高德/腾讯 POI API
- 政府公开名单 + 人工核实

## 许可证

私有项目，未经授权请勿转载。
