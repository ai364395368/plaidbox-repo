# PlaidBox 第三方应用源（自建）

## 目录说明
- `pkgs/`：放置 `.tpkg.tar.gz` 应用包
- `icons/`：脚本自动从包内提取的 PNG 图标
- `index.json`：源索引（`tesla-appstore-index/v2`）
- `index.json.sig`：ECDSA P-256 签名文件
- `repo.pub`：源公钥
- `repo.key`：源私钥（**已在 `.gitignore` 中排除，请自行妥善备份，切勿上传**）

## 更新与发布流程
1. 把新的 `.tpkg.tar.gz` 放入 `pkgs/`
2. 运行生成脚本（将 URL 换成你的 GitHub Pages 地址）：
   ```bash
   python3 build_repo.py --base-url https://<你的GitHub用户名>.github.io/plaidbox-repo
   ```
3. 提交并推送到 GitHub：
   ```bash
   git add .
   git commit -m "update repo index"
   git push
   ```
4. 在 GitHub 仓库 → **Settings → Pages** → Source 选择 `Deploy from a branch`，Branch 选择 `main` / `/ (root)`。
5. 车机 PlaidBox 商店 → **添加源**，填入：
   ```text
   https://<你的GitHub用户名>.github.io/plaidbox-repo/index.json
   ```
