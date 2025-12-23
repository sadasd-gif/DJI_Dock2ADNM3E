import os
import json
import time
import math
import urllib.parse
import urllib.request
import qrcode
import tornado.web


class NavigationQRHandler(tornado.web.RequestHandler):
    """生成导航二维码: POST /api/navigation/qr {lng, lat, name} -> {navLink, qr_image}"""
    def initialize(self, config):
        self.config = config
        app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.static_results_dir = os.path.join(app_root, 'static', 'results')
        self.qr_output_dir = os.path.join(self.static_results_dir, 'qr_codes')
        os.makedirs(self.qr_output_dir, exist_ok=True)

    def post(self):
        try:
            if not self.request.body:
                self.set_status(400)
                self.write({"success": False, "message": "请求体为空"})
                return
            data = json.loads(self.request.body)
            lng = data.get('lng')
            lat = data.get('lat')
            name = data.get('name') or '目的地'
            if lng is None or lat is None:
                self.set_status(400)
                self.write({"success": False, "message": "缺少经纬度参数lng/lat"})
                return

            # WGS84 -> GCJ-02
            glng, glat = self._wgs84_to_gcj02(float(lng), float(lat))
            web_uri = f"https://uri.amap.com/marker?position={glng},{glat}&name={urllib.parse.quote(str(name))}&src=航线规划&coordinate=gaode"

            ts = int(time.time())
            qr_filename = f"nav_{ts}.png"
            app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            qr_path = os.path.join(app_root, 'static', 'results', 'qr_codes', qr_filename)

            qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
            qr.add_data(web_uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(qr_path)

            self.write({
                "success": True,
                "data": {
                    "navLink": web_uri,
                    "qr_image": f"/static/results/qr_codes/{qr_filename}"
                }
            })
        except Exception as e:
            self.set_status(500)
            self.write({"success": False, "message": f"生成导航二维码失败: {str(e)}"})

    def _wgs84_to_gcj02(self, lng, lat):
        if self._out_of_china(lng, lat):
            return lng, lat
        dlat = self._transform_lat(lng - 105.0, lat - 35.0)
        dlng = self._transform_lng(lng - 105.0, lat - 35.0)
        radlat = lat / 180.0 * math.pi
        magic = 1 - 0.006693421622965943 * (math.sin(radlat) ** 2)
        sqrtmagic = math.sqrt(magic)
        dlat = (dlat * 180.0) / ((6378245.0 * (1 - 0.006693421622965943)) / (magic * sqrtmagic) * math.pi)
        dlng = (dlng * 180.0) / (6378245.0 / sqrtmagic * math.cos(radlat) * math.pi)
        return lng + dlng, lat + dlat

    def _out_of_china(self, lng, lat):
        return not (73.66 < lng < 135.05 and 3.86 < lat < 53.55)

    def _transform_lat(self, x, y):
        ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
        ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
        ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
        ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
        return ret

    def _transform_lng(self, x, y):
        ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
        ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
        ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
        ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
        return ret


class NavigationSearchHandler(tornado.web.RequestHandler):
    """地址联想: GET /api/navigation/search?query=北京 -> [{name,lng,lat}]"""
    def initialize(self, config):
        self.config = config

    def get(self):
        try:
            q = self.get_argument('query', '').strip()
            if not q:
                self.write({"success": True, "data": []})
                return

            # 使用Nominatim进行地点搜索（无需密钥），返回WGS84坐标
            url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(q)}&format=json&addressdetails=1&limit=6"
            req = urllib.request.Request(url, headers={"User-Agent": "DJ_Dock2/NavigationSearch"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read()
            results = json.loads(raw.decode('utf-8'))
            suggestions = []
            for item in results:
                name = item.get('display_name')
                lng = float(item.get('lon'))
                lat = float(item.get('lat'))
                suggestions.append({"name": name, "lng": lng, "lat": lat})

            self.write({"success": True, "data": suggestions})
        except Exception as e:
            self.set_status(500)
            self.write({"success": False, "message": f"地址联想失败: {str(e)}"})