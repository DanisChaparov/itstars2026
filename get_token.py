import webbrowser

APP_ID = "54521036"

url = (
    f"https://oauth.vk.com/authorize"
    f"?client_id={APP_ID}"
    f"&scope=messages,wall,photos,groups,offline,manage"
    f"&redirect_uri=https://oauth.vk.com/blank.html"
    f"&display=page"
    f"&response_type=token"
    f"&v=5.131"
)

print("Открываю браузер...")
print("Нажми 'Разрешить' на странице ВКонтакте")
print("Потом скопируй ВСЁ из адресной строки и вставь сюда:\n")

webbrowser.open(url)

url_input = input("Вставь сюда полный URL из адресной строки: ").strip()

if "access_token=" in url_input:
    token = url_input.split("access_token=")[1].split("&")[0]
    print(f"\n✅ Твой токен:\n{token}")
    print(f"\nВставь в .env файл:\nVK_TOKEN={token}")
else:
    print("❌ Токен не найден в ссылке. Попробуй ещё раз.")
