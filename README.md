# GPT Image 2 Scale Validation

基于 [球球 Token](https://qiuqiutoken.com/) 生图接口制作的模型比例与尺寸验证页面。

项目对接口中的 30 个 `firefly-gpt-image` 模型进行真实生图测试，覆盖：

- 1K、2K、4K 三个分辨率档位
- 16:9、1:1、21:9、2:3、3:2、3:4、4:3、4:5、5:4、9:16 十种比例
- 实际图片预览、像素宽高、比例、格式、文件大小和请求耗时
- 提示词及脱敏后的请求参数

## 查看报告

直接在浏览器中打开 `index.html`，或启动一个本地静态服务：

```bash
python3 -m http.server 8000
```

然后访问 `http://localhost:8000/`。

## 重新执行验证

将球球 Token API 令牌通过环境变量传入，令牌不会写入生成的报告：

```bash
export QIUQIU_TOKEN="your-api-token"
export QIUQIU_CONCURRENCY=8
./run-validation.sh
```

默认请求地址：

```text
https://qiuqiutoken.com/v1/images/generations
```

## 文件说明

- `index.html`：验证结果展示页
- `data.js`：已测试模型的结构化结果
- `assets/`：生成的测试图片及球球 Token Logo
- `models.txt`：待测试模型列表
- `run-validation.sh`：并发请求与结果生成脚本
- `build-data.py`：提取图片宽高和比例数据

## 安全说明

不要将真实 API 令牌写入代码、HTML 或 Git 提交中。请始终使用环境变量传入令牌。
