import requests
url="https://www.bqg128.cc/user/search.html?q="
def search_book(key):
    try:
        response=requests.get(url+key)
        if response.status_code==200:
            print(response.json())
            return response.json()
        else:
            print(response.json())
            return None
    except Exception as e:
        print(e)
        return None
data=search_book("龙族")
url_enter="https://www.bqg128.cc"
total_url=url_enter+data[0]["url_list"]
response=requests.get(total_url)
if response.status_code==200:
    print(response.text)
else:
    print(response.text)
# print(response.text)
# print(response.json())

# https://www.bqg128.cc/user/search.html?q=%E9%BE%99%E6%97%8F