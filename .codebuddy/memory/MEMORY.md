# 项目记忆

## 项目概述
- **名称**：RemoteIDReceiver
- **用途**：无人机 Remote ID 被动监控平台，通过 WiFi Beacon 帧捕获、解码、存储和可视化民用无人机的广播身份信息
- **开发者**：HSLU（卢塞恩应用科学大学）与瑞士网络防御校园（Cyber Defence Campus）
- **许可证**：MIT

## 技术栈
- **后端**：Python / FastAPI / Scapy / SQLAlchemy / SQLite / Uvicorn
- **前端**：Vue 3 (Composition API) / MapLibre GL JS / Pinia / Vite / TailwindCSS
- **协议支持**：ASD-STAN prEN 4709-002 + DJI 私有协议 (v1/v2/LTE)

## 项目结构
- `Receiver/backend/dronesniffer/` — Python 后端核心
- `Receiver/frontend/` — Vue.js 前端
- `Reports/` — 论文报告 PDF

## 关键架构模式
- 策略模式（协议解析 + 前端可视化）
- 生产者-消费者模式（线程池解耦）
- TimeBuffer 批量写入/广播
- 工厂模式创建 FastAPI 应用
- 观察者模式（WebSocket 广播）
