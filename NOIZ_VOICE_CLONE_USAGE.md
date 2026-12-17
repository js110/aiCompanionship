# Noiz 云端音色接口

此兼容接口与 [本地参考音色](README.md#本地音色) 分开。调用时会把录音或要朗读的内容发送给第三方。仅使用本人或已获相应授权的声音。费用、可用语种、录音要求和数据保留应以服务商当前说明为准。

在后端配置 `NOIZ_API_KEY` 及 `NOIZ_API_BASE_URL` 后重启。以下路径均相对后端根地址。

1. 通过 `POST /api/voice-clone` 提交 JSON，其中 `voice_name` 为音色名，`audio_data` 为录音的 Base64 正文。只有在具备授权时才能将布尔字段 `authorized` 设为 `true`。缺失或拒绝确认时服务器拒绝创建。
2. 通过 `GET /api/voice-clone` 列出可用声音。保存返回的完整 `voice_id`，包括 `noiz_` 前缀。
3. 通过 `POST /api/tts` 提交 `voice_id` 和 `text`。当前 Noiz 适配器只接收不超过 200 字的普通话。可通过 `PUT /api/persona/{id}` 绑定音色。
4. 删除前先将使用该音色的伴侣切换到其他声音。再调用 `DELETE /api/voice-clone/{voice_id}`。若远端请求失败，请到服务商后台核对。不要仅凭本地缓存判断远端删除结果。

Noiz 接口在服务失败时不再生成模拟音色或静音。旧的模拟音色无法用于真人声音合成。此接口依赖第三方服务，需使用有效账户另行验证。
