import sys
import os
import time
import logging
import io
import shutil
import re
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text 

# Import kết nối và model
from database import SessionLocal, engine
import models

# Selenium
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Setup Logging
try:
    if sys.stdout.encoding.lower() != 'utf-8':
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
except:
    pass

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("PC1_Bot")

class MuasamcongDBBot:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.download_dir = os.path.join(self.base_dir, "downloads")
        self.driver_path = os.path.join(self.base_dir, "msedgedriver.exe")
        
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
            
        try:
            self.db: Session = SessionLocal()
            self.db.execute(text("SELECT 1")) 
            logger.info("-> Kết nối Database thành công!")
        except Exception as e:
            logger.error(f"-> LỖI KẾT NỐI DATABASE: {e}")
            logger.error("-> Vui lòng kiểm tra user/pass trong database.py")
            sys.exit(1) 
        
        self.edge_options = Options()
        self.edge_options.add_argument("--window-size=1920,1080")
        
        self.prefs = {
            "download.default_directory": self.download_dir,
            "download.prompt_for_download": False,
            "plugins.always_open_pdf_externally": True
        }
        self.edge_options.add_experimental_option("prefs", self.prefs)

    def start_driver(self):
        if not os.path.exists(self.driver_path):
            logger.error("Không tìm thấy msedgedriver.exe")
            return None
        return webdriver.Edge(service=Service(self.driver_path), options=self.edge_options)

    # ---------------------------------------------------------
    # HELPER FUNCTIONS
    # ---------------------------------------------------------
    def parse_date(self, date_str):
        if not date_str: return None
        date_str = date_str.strip()
        try:
            return datetime.strptime(date_str, "%d/%m/%Y %H:%M")
        except:
            try:
                return datetime.strptime(date_str, "%d/%m/%Y")
            except:
                return None

    def clean_money(self, money_str):
        if not money_str: return None
        # Xóa chữ VND, dấu chấm, phẩy, khoảng trắng
        clean_str = re.sub(r'[^\d]', '', money_str)
        try:
            return float(clean_str)
        except:
            return None

    # --- [CẬP NHẬT MỚI] HÀM TÌM KIẾM THÔNG MINH HƠN ---
    def get_info_by_label(self, driver, label_text):
        """
        Thử 3 chiến thuật tìm kiếm khác nhau để đảm bảo bắt được dữ liệu
        dù cấu trúc HTML thay đổi.
        """
        # Danh sách các mẫu XPath phổ biến trên Web Mua Sắm Công
        xpaths = [
            # Cách 1: Tìm div chứa text chính xác -> Lấy div anh em ngay sau
            f"//div[normalize-space(text())='{label_text}']/following-sibling::div",
            
            # Cách 2: Tìm text nằm trong bất kỳ thẻ nào (span, strong...) -> Ra thẻ cha -> Lấy div anh em
            f"//*[contains(text(), '{label_text}')]/ancestor::div[1]/following-sibling::div",
            
            # Cách 3: Tìm theo kiểu Grid/Row (Tìm thẻ chứa text -> Lên cấp cha (Row) -> Lấy cột thứ 2)
            f"//*[contains(text(), '{label_text}')]/ancestor::div[contains(@class, 'row') or contains(@class, 'col')]/parent::*/div[2]"
        ]

        for xpath in xpaths:
            try:
                elements = driver.find_elements(By.XPATH, xpath)
                for el in elements:
                    text_val = el.text.strip()
                    # Chỉ lấy nếu có dữ liệu và không phải chính label đó
                    if text_val and text_val != label_text:
                        return text_val
            except:
                continue
        
        return None

    # ---------------------------------------------------------
    # DATABASE LOGIC
    # ---------------------------------------------------------
    def save_package_to_db(self, data):
        try:
            # 1. Check KHLCNT
            if data.get('ma_khlcnt'):
                khlcnt = self.db.query(models.KeHoachLuaChonNhaThau).filter_by(ma_khlcnt=data['ma_khlcnt']).first()
                if not khlcnt:
                    new_kh = models.KeHoachLuaChonNhaThau(
                        ma_khlcnt=data['ma_khlcnt'],
                        ten_du_an=data.get('ten_du_an'),
                        trang_thai="AUTO_CREATED"
                    )
                    self.db.add(new_kh)
                    self.db.commit()

            # 2. Save/Update Package
            pkg = self.db.query(models.BiddingPackage).filter(
                models.BiddingPackage.ma_tbmt == data['ma_tbmt']
            ).first()

            if not pkg:
                logger.info(f"-> [DB] INSERT NEW: {data['ma_tbmt']}")
                pkg = models.BiddingPackage(**data)
                self.db.add(pkg)
            else:
                logger.info(f"-> [DB] UPDATE: {data['ma_tbmt']}")
                for key, value in data.items():
                    if value is not None:
                        setattr(pkg, key, value)
            
            self.db.commit()
            return pkg.hsmt_id
        except Exception as e:
            self.db.rollback()
            logger.error(f"Lỗi lưu DB: {e}")
            return None

    def update_file_path(self, ma_tbmt, file_path, file_name):
        try:
            pkg = self.db.query(models.BiddingPackage).filter_by(ma_tbmt=ma_tbmt).first()
            if pkg:
                new_file = models.BiddingPackageFile(
                    hsmt_id=pkg.hsmt_id,
                    file_name=file_name,
                    file_type="HSMT",
                    file_path=file_path
                )
                self.db.add(new_file)
                self.db.commit()
        except Exception as e:
            logger.error(f"Lỗi update file: {e}")

    # ---------------------------------------------------------
    # MAIN LOGIC
    # ---------------------------------------------------------
    def process_package(self, url):
        driver = self.start_driver()
        if not driver: return

        try:
            logger.info(f"--- Đang truy cập: {url} ---")
            driver.get(url)
            
            # Chờ lâu hơn một chút để đảm bảo toàn bộ DOM được render
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(text(), 'Thông tin gói thầu')]"))
            )
            time.sleep(3) # Thêm sleep để chắc chắn JS chạy xong

            # --- 1. SCRAPING ---
            def get_txt(lbl): return self.get_info_by_label(driver, lbl)

            # Lấy giá
            gia_du_toan = get_txt("Dự toán mua sắm") or get_txt("Giá gói thầu") or get_txt("Giá dự toán")
            
            raw_data = {
                "ma_tbmt": get_txt("Mã E-TBMT") or get_txt("Mã TBMT"),
                "duong_dan_goi_thau": driver.current_url,
                "phien_ban_thay_doi": get_txt("Phiên bản thay đổi"),
                "ngay_dang_tai": self.parse_date(get_txt("Ngày đăng tải")),
                "ma_khlcnt": get_txt("Mã KHLCNT"),
                "phan_loai_khlcnt": get_txt("Phân loại KHLCNT"),
                "ten_du_an": get_txt("Tên dự toán mua sắm") or get_txt("Tên dự án"),
                "quy_trinh_ap_dung": get_txt("Quy trình áp dụng"),
                "ten_goi_thau": get_txt("Tên gói thầu"),
                "chu_dau_tu": get_txt("Chủ đầu tư") or get_txt("Bên mời thầu"),
                "chi_tiet_nguon_von": get_txt("Chi tiết nguồn vốn"),
                "linh_vuc": get_txt("Lĩnh vực"),
                "hinh_thuc_lua_chon_nha_thau": get_txt("Hình thức LCNT") or get_txt("Hình thức lựa chọn nhà thầu"),
                "loai_hop_dong": get_txt("Loại hợp đồng"),
                "trong_nuoc_hoac_quoc_te": True if (get_txt("Trong nước/Quốc tế") == "Trong nước") else False,
                "phuong_thuc_lua_chon_nha_thau": get_txt("Phương thức LCNT") or get_txt("Phương thức lựa chọn nhà thầu"),
                "thoi_gian_thuc_hien_goi_thau": get_txt("Thời gian thực hiện gói thầu"),
                "goi_thau_co_nhieu_phan_lo": True if (get_txt("Gói thầu có nhiều phần/lô") == "Có") else False,
                "hinh_thuc_du_thau": get_txt("Hình thức dự thầu"),
                
                # --- PHẦN KHÓ LẤY ---
                "dia_diem_phat_hanh_e_hsmt": get_txt("Địa điểm phát hành e-HSMT"), 
                "chi_phi_nop": self.clean_money(get_txt("Chi phí nộp e-HSDT")),
                "dia_diem_nhan_e_hsdt": get_txt("Địa điểm nhận e-HSDT"),
                # ---------------------
                
                "dia_diem_thuc_hien_goi_thau": get_txt("Địa điểm thực hiện gói thầu"),
                "thoi_diem_dong_thau": self.parse_date(get_txt("Thời điểm đóng thầu") or get_txt("Thời điểm kết thúc chào giá trực tuyến")),
                "thoi_diem_mo_thau": self.parse_date(get_txt("Thời điểm mở thầu") or get_txt("Thời điểm bắt đầu chào giá trực tuyến")),
                "dia_diem_mo_thau": get_txt("Địa điểm mở thầu"),
                "hieu_luc_hsdt": get_txt("Hiệu lực HSDT") or get_txt("Hiệu lực hồ sơ dự thầu") or get_txt("Hiệu lực của đơn dự thầu"),
                "so_tien_dam_bao_du_thau": self.clean_money(get_txt("Số tiền bảo đảm dự thầu") or get_txt("Số tiền đảm bảo dự thầu")),
                "hinh_thuc_dam_bao_du_thau": get_txt("Hình thức đảm bảo dự thầu"),
                "loai_cong_trinh": get_txt("Loại công trình"),
                "so_quyet_dinh_phe_duyet": get_txt("Số quyết định phê duyệt"),
                "ngay_phe_duyet": self.parse_date(get_txt("Ngày phê duyệt")),
                "co_quan_ban_hanh_quyet_dinh": get_txt("Cơ quan ban hành quyết định"),
                "quyet_dinh_phe_duyet": get_txt("Nội dung quyết định phê duyệt") or get_txt("Quyết định phê duyệt"),
                "trang_thai": models.PackageStatus.INTERESTED
            }

            logger.info(f"Mã TBMT: {raw_data['ma_tbmt']}")
            # Log ra để kiểm tra
            logger.info(f"--> [DEBUG] Địa điểm nhận: {raw_data['dia_diem_nhan_e_hsdt']}")
            logger.info(f"--> [DEBUG] Chi phí nộp: {raw_data['chi_phi_nop']}")

            if not raw_data['ma_tbmt']:
                logger.error("Không lấy được Mã TBMT -> Bỏ qua.")
                return

            # --- 2. SAVE DB ---
            hsmt_id = self.save_package_to_db(raw_data)
            
            if not hsmt_id:
                logger.error("Lưu DB thất bại. Dừng quy trình.")
                return 

            # --- 3. DOWNLOAD FILE ---
            logger.info("-> Chuyển sang tải file...")
            driver.execute_script("window.scrollTo(0, 0)")
            
            try:
                # Tab HSMT
                tab_xpath = "//div[contains(@class, 'ant-tabs-tab')]//div[contains(text(), 'Hồ sơ mời thầu')]"
                tab_hsmt = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.XPATH, tab_xpath)))
                tab_hsmt.click()
                time.sleep(3)

                # Nút Tải
                download_xpath = "//button[contains(text(), 'Tải tất cả biểu mẫu webform')] | //span[contains(text(), 'Tải về')] | //i[contains(@class, 'fa-download')]/parent::button"
                btn_tai = WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.XPATH, download_xpath)))
                btn_tai.click()
                time.sleep(2)

                # Check Tab mới
                if len(driver.window_handles) > 1:
                    driver.switch_to.window(driver.window_handles[-1])
                    try:
                        real_dl = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Tải về')]")))
                        real_dl.click()
                    except: pass
                
                # Chờ tải
                logger.info("Đang chờ file...")
                timeout = 60
                elapsed = 0
                downloaded_file = None
                while elapsed < timeout:
                    files = [f for f in os.listdir(self.download_dir) if not f.endswith('.crdownload') and not f.endswith('.tmp')]
                    if files:
                        downloaded_file = files[0]
                        break
                    time.sleep(1)
                    elapsed += 1
                
                if downloaded_file:
                    save_dir = os.path.join(self.base_dir, "storage", raw_data['ma_tbmt'].replace('/', '_'))
                    if not os.path.exists(save_dir): os.makedirs(save_dir)
                    
                    final_path = os.path.join(save_dir, downloaded_file)
                    if os.path.exists(final_path): os.remove(final_path)
                    
                    shutil.move(os.path.join(self.download_dir, downloaded_file), final_path)
                    logger.info(f"Đã lưu file: {final_path}")
                    self.update_file_path(raw_data['ma_tbmt'], final_path, downloaded_file)
                else:
                    logger.warning("Không thấy file tải về sau 60s.")

            except Exception as e:
                logger.error(f"Lỗi tải file: {e}")

        except Exception as e:
            logger.error(f"Lỗi chung: {e}")
        finally:
            driver.quit()

if __name__ == "__main__":
    bot = MuasamcongDBBot()
    # Link test
    bot.process_package("https://muasamcong.mpi.gov.vn/web/guest/contractor-selection?p_p_id=egpportalcontractorselectionv2_WAR_egpportalcontractorselectionv2&p_p_lifecycle=0&p_p_state=normal&p_p_mode=view&_egpportalcontractorselectionv2_WAR_egpportalcontractorselectionv2_render=detail-v2&type=es-notify-contractor&stepCode=notify-contractor-step-1-tbmt&id=9b56b3a8-5f23-48d8-a64c-8ef2954f693f&notifyId=9b56b3a8-5f23-48d8-a64c-8ef2954f693f&inputResultId=undefined&bidOpenId=undefined&techReqId=undefined&bidPreNotifyResultId=undefined&bidPreOpenId=undefined&processApply=LDT&bidMode=1_MTHS&notifyNo=IB2500552483&planNo=PL2500311940&pno=undefined&step=tbmt&isInternet=1&caseKHKQ=undefined&bidForm=CHCT")