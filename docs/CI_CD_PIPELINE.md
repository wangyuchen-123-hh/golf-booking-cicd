# Golf Booking CI/CD 流水线说明

## 流程

GitHub 提交 → SCM 轮询触发 → Jenkins 检出 → 安装依赖 → 编译检查 → 自动化测试 → JUnit/覆盖率归档 → ZIP 制品 → 本机部署 → 健康检查 → 构建结果。

## Jenkins 触发方式

当前实验 Jenkins 运行在本机，GitHub 无法访问 `127.0.0.1:8080`，因此采用 `pollSCM('* * * * *')` 每分钟检测提交。该触发器真实依赖 Git 仓库的最新 commit，不依赖人工点击“立即构建”。若将 Jenkins 暴露到可信 HTTPS 域名，可改用 GitHub Webhook：

1. GitHub 仓库 Settings → Webhooks → Add webhook。
2. Payload URL 填写 `https://<jenkins-host>/github-webhook/`。
3. Content type 选择 `application/json`。
4. 事件选择 `push` 与 `pull_request`。
5. Jenkins 安装 GitHub 插件并配置凭据；私网 Jenkins 可使用 GitHub Actions 出站通知或内网穿透，但需同步限制来源与保护密钥。

## 发布与部署扩展

本实验满足“测试通过后部署到本机并检查真实入口”。生产扩展路径如下：

- 制品从 Jenkins 上传到 Nexus/Artifactory，并记录 SHA-256、构建号和 Git commit。
- 部署到测试环境后执行 API 契约测试与 Selenium 端到端测试。
- 使用 Jenkins 审批门禁后部署生产，支持蓝绿或滚动发布。
- 失败时依据上一版镜像和数据库迁移脚本回滚。
- 通过邮件、企业微信或钉钉通知构建结果；仅在失败或状态变化时通知。
- 使用 Jenkins 凭据库注入部署密钥，日志中对 Token、Cookie 和密码脱敏。
- 增加 SonarQube 质量门禁、依赖漏洞扫描和许可证检查。

