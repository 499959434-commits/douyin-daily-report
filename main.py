# main.py  ——  抖音视频日报（通义千问 + 可灵AI版，已移除飞桂依赖）

import requests
import time
from datetime import datetime

# 导入密钥
try:
    from config import DASHSCOPE_API_KEY, KLING_API_KEY, WECOM_WEBHOOK, TIANAPI_KEY
except ImportError as e:
    print("错误：无法导入 config.py，请检查文件是否存在和变量名是否正确")
    print(e)
    exit(1)

# 检查密钥是否为空
if not DASHSCOPE_API_KEY or not KLING_API_KEY or not WECOM_WEBHOOK or not TIANAPI_KEY:
    print("错误：config.py 中缺少必要密钥！")
    print("请检查 DASHSCOPE_API_KEY, KLING_API_KEY, WECOM_WEBHOOK, TIANAPI_KEY 是否都已填写")
    exit(1)

print("密钥加载成功，开始生成今日视频日报...")

# 临时热榜数据（等你注册天聚API后再替换这里）
def get_hot_list():
    url = f"https://apis.tianapi.com/douyinhot/index?key={TIANAPI_KEY}"
    try:
        r = requests.get(url, timeout=15)
        data = r.json()
        if data.get('code') == 200:
            newslist = data.get('newslist', [])
            # 格式兼容：返回热搜词 + 示例分享链接（后续可扩展真实视频）
            return [{'desc': item['word'], 'share_url': f"https://v.douyin.com/search/{item['word']}"} for item in newslist[:5]]
        else:
            print(f"API错误: {data.get('msg')}")
            return []
    except Exception as e:
        print(f"获取热榜失败: {e}")
        return []
def parse_video(share_url):
    api = f"https://tenapi.cn/v2/video?url={share_url}"
    try:
        r = requests.get(api, timeout=15)
        j = r.json()
        if j.get('code') == 200:
            d = j.get('data', {})
            return {
                "title": d.get('title', '未知标题'),
                "cover": d.get('cover', ''),
                "no_watermark": d.get('video', {}).get('no_watermark', ''),
                "author": d.get('author', {}).get('nickname', '未知作者'),
                "play": d.get('statistics', {}).get('play_count', 0),
                "digg": d.get('statistics', {}).get('digg_count', 0),
            }
    except Exception as e:
        print(f"解析失败 {share_url}: {e}")
    return None

def deep_analyze(info):
    payload = {
        "model": "qwen-vl-max",
        "input": {
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "video", "video": info['no_watermark']},
                    {"type": "text", "text": f"分析这个抖音爆款视频：标题 {info['title']}，播放 {info['play']//10000}万\n1. 30字总结\n2. 为什么爆\n3. 三个吸粉点\n4. 三个可抄技巧"}
                ]
            }]
        }
    }
    headers = {"Authorization": f"Bearer {DASHSCOPE_API_KEY}", "Content-Type": "application/json"}
    try:
        r = requests.post("https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation", json=payload, headers=headers, timeout=90)
        result = r.json()
        return result['output']['choices'][0]['message']['content'][0]['text']
    except Exception as e:
        return f"分析失败: {e}"

def generate_script(analyses):
    prompt = f"生成一个90秒抖音视频脚本，拆解今天5个热视频涨粉技巧：\n" + "\n".join(analyses)
    payload = {"model": "qwen-max", "input": {"messages": [{"role": "user", "content": prompt}]}}
    headers = {"Authorization": f"Bearer {DASHSCOPE_API_KEY}", "Content-Type": "application/json"}
    try:
        r = requests.post("https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation", json=payload, headers=headers)
        return r.json()['output']['choices'][0]['message']['content']
    except Exception as e:
        return "脚本生成失败"

def send_to_wecom(message):
    proxies = {'http': 'http://proxy.server:3128', 'https': 'http://proxy.server:3128'}
    payload = {"msgtype": "text", "text": {"content": message}}
    try:
        requests.post(WECOM_WEBHOOK, json=payload, proxies=proxies)
        print("已推送到企业微信群")
    except Exception as e:
        print(f"推送失败: {e}")

def main():
    videos = get_hot_list()
    analyses = []

    for i, item in enumerate(videos[:5], 1):
        info = parse_video(item['share_url'])
        if info and info.get('no_watermark'):
            print(f"[{i}/5] 正在分析...")
            analysis = deep_analyze(info)
            analyses.append(f"第{i}名：{info['title']}\n{analysis}")
            time.sleep(10)
        else:
            analyses.append(f"第{i}名：解析失败")

    script = generate_script(analyses)
    result_text = f"今日抖音热点涨粉日报（测试版）\n\n{script}\n\n（视频生成部分待可灵API稳定后开启）"
    send_to_wecom(result_text)
    print("日报生成完成！")

if __name__ == "__main__":
    main()