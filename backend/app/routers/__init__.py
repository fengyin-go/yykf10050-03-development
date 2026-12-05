"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import resource, version_review

# 版本对照复核路由携带固定前缀 /api/version-review，需先于通用 /api/{module} 注册。
ROUTERS = [version_review, resource]
