# 高尔夫预约与挥杆测评系统

本项目用于《智能软件工程》实验 8：Jenkins 设置 CI/CD 流水线。系统由黄金高尔夫预约系统的 Flask 业务代码、自动化测试和 Jenkins 声明式流水线组成，覆盖登录、场地筛选、预约、冲突校验、会员折扣、预约查询与取消流程。

## GitHub 仓库

<https://github.com/wangyuchen-123-hh/golf-booking-cicd>

`main` 分支的提交会由 Jenkins 每分钟自动轮询，并触发完整的构建、测试和部署健康检查。

## 技术栈

- Python 3.13
- Flask
- pytest + pytest-cov
- Selenium 4 + Microsoft Edge
- Jenkins 2.580.3 LTS

## 本地运行

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m flask --app app run --port 5050
```

浏览器访问 `http://127.0.0.1:5050`，健康检查接口为 `http://127.0.0.1:5050/health`。

演示账号：

- 手机号：`13800001111`
- 密码：`Golf123`

## 自动化测试

```powershell
.venv\Scripts\python.exe -m pytest tests\test_service.py tests\test_routes.py `
  --junitxml=build\test-results\junit.xml `
  --cov=booking --cov=app `
  --cov-report=term-missing `
  --cov-report=html:build\test-results\coverage-html
```

## Jenkins 流水线

`Jenkinsfile` 包含以下阶段：

1. Checkout：检出 GitHub 源码并显示最新提交。
2. Prepare Python Environment：创建虚拟环境并安装锁定范围内的依赖。
3. Compile Check：执行 Python 字节码编译检查。
4. Automated Tests：运行单元/路由测试并生成 JUnit XML 与 HTML 覆盖率报告。
5. Package Release：生成带构建编号的 ZIP 发布制品。
6. Deploy and Health Check：启动 Flask 应用，验证 `/health` 与 `/login`。

流水线使用 `pollSCM` 每分钟检测 GitHub 提交；生产环境应在 Jenkins 可被公网访问时将触发器升级为 GitHub Webhook。

## 业务规则

- 只能预约未来时段，且必须位于场地开放时间内。
- 单次预约至少 30 分钟，并须为 30 分钟的整数倍。
- 同一场地的已确认预约不可重叠，首尾相接允许。
- 会员享 9 折优惠。
- 开场前至少 2 小时取消，退款为实付金额的 80%。

## 部署边界

本实验的部署阶段在本机 `127.0.0.1:5050` 启动并验证应用，用于演示“测试通过后部署”。生产部署应使用 HTTPS、反向代理、独立运行账号、密钥托管、制品仓库、审批和回滚机制；`GOLF_BOOKING_SECRET` 必须由 Jenkins 凭据或密钥管理服务注入，不能写入源码。

