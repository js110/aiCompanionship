# SSH 远程服务器配置说明

## 配置详情
- 服务器地址: 10.100.120.73
- 端口: 22
- 用户名: jiangsheng
- 密码: js123456

## 已完成的配置

1. SSH配置文件 (~/.ssh/config) 已更新，添加了以下主机配置:
   ```
   Host alwaysbyyourside
     HostName 10.100.120.73
     User jiangsheng
     Port 22
     IdentityFile ~/.ssh/alwaysbyyourside_key
   ```

2. 已生成专用SSH密钥对:
   - 私钥: ~/.ssh/alwaysbyyourside_key
   - 公钥: ~/.ssh/alwaysbyyourside_key.pub

3. SSH密钥已添加到SSH代理

## 连接方式

### 方法1: 使用脚本连接
```bash
# 使用完整连接信息
./connect_server.sh

# 使用SSH配置别名
./connect_with_alias.sh
```

### 方法2: 直接使用SSH命令
```bash
# 使用完整连接信息
ssh -p 22 jiangsheng@10.100.120.73

# 使用SSH配置别名
ssh alwaysbyyourside
```

## 首次连接注意事项
首次连接时，系统可能会提示确认服务器指纹，请输入 "yes" 确认。
如果配置了公钥认证成功，您将无需输入密码即可登录。
如果公钥认证未生效，系统会提示您输入密码(js123456)。

## 故障排除
如果遇到连接问题，请检查:
1. 网络连接是否正常
2. 服务器是否开启且可访问
3. 防火墙设置是否允许SSH连接(端口22)
4. 用户名和密码是否正确