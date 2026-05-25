import os

# 固定扫描你的文件夹
folder_path = r"D:\Schedule Pomodoro"

print("="*60)
print("📂 D:\\Schedule Pomodoro 所有文件列表")
print("="*60)

for root, dirs, files in os.walk(folder_path):
    # 控制层级，避免太多内容
    level = root.replace(folder_path, "").count(os.sep)
    if level > 3:
        continue

    indent = "  " * level
    if root == folder_path:
        folder_name = "【根目录】"
    else:
        folder_name = os.path.basename(root)
    print(f"{indent}{folder_name}/")

    for file in files:
        print(f"  {indent}{file}")

print("\n✅ 遍历完成！截图发给我，我帮你筛选！")
