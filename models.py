from sqlalchemy import Column, Integer, Numeric, String, Boolean, DateTime, Float, ForeignKey, Text, Date, Enum, Unicode
from sqlalchemy.orm import relationship, sessionmaker, Mapped, mapped_column
from sqlalchemy.sql import func
from sqlalchemy.ext.hybrid import hybrid_property
import enum
from typing import Optional, List
from database import Base
from datetime import date, datetime

# --- ENUMS (Định nghĩa các trạng thái nghiệp vụ) [cite: 64, 140, 150] ---
class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"             # Lãnh đạo
    BID_MANAGER = "BID_MANAGER"     # Trưởng phòng / Chủ trì
    SPECIALIST = "SPECIALIST"       # Chuyên viên
    ENGINEER = "ENGINEER"           # Kỹ sư
    
class PackageStatus(str, enum.Enum):
    NEW = "NEW"
    INTERESTED = "INTERESTED" # Quan tâm
    NO_GO = "NO_GO" # Không dự thầu
    BIDDING = "BIDDING" # Dự thầu
    SUBMITTED = "SUBMITTED" # Đã nộp
    CLOSED = "CLOSED"

class TaskStatus(str, enum.Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_REVIEW = "PENDING_REVIEW" # Chờ duyệt
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"

# ==========================================
# 1. PHÂN HỆ QUẢN TRỊ (ADMIN) [cite: 40, 199]
# ==========================================

class User(Base):
    __tablename__ = "users"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column((String), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.ENGINEER, nullable=False)
    status: Mapped[bool] = mapped_column(Boolean, default=True)

class CrawlerConfig(Base):
    __tablename__ = "crawler_configs"
    config_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    keywords: Mapped[str] = mapped_column(Text) # JSON list từ khóa [cite: 172]
    exclude_keywords: Mapped[str] = mapped_column(Text)
    scheduled_start: Mapped[str] = mapped_column(String(10)) # VD: "02:00" [cite: 50]
    scheduled_end: Mapped[str] = mapped_column(String(10))   # VD: "04:00"
    source_urls: Mapped[str] = mapped_column(Text)
    
# ==========================================
# 2. PHÂN HỆ ĐẦU VÀO (INPUT & HSMT) [cite: 44, 46]
# ==========================================
class BiddingPackage(Base):
    __tablename__ = "bidding_packages"
    
    hsmt_id : Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    #thông tin cơ bản
    ma_tbmt:Mapped[str] = mapped_column(String(50), unique=True, index=True) # Mã TBMT để check trùng 
    phien_ban_thay_doi: Mapped[str] = mapped_column(String(10), default='00')
    ngay_dang_tai: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True) # 05/12/2025 11:23
    #thông tin chung của KHLCNT
    ma_khlcnt: Mapped[str] = mapped_column(String(20), ForeignKey("ke_hoach_lua_chon_nha_thau.ma_khlcnt"))     # Mã KHLCNT (PL24...)
    phan_loai_khlcnt: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # Chi thường xuyên
    ten_du_an:Mapped[str] = mapped_column(String(500))   # Tên dự toán mua sắm
    #thông tin gói thầu
    quy_trinh_ap_dung: Mapped[Optional[str]] = mapped_column(String(255), nullable=True) # Quy trình áp dụng (Luật Đấu thầu...)
    ten_goi_thau:Mapped[str] = mapped_column(String(500), nullable=False) # Tên gói thầu
    chu_dau_tu:Mapped[str] = mapped_column(String(255)) # Bên mời thầu, chủ đầu tư
    chi_tiet_nguon_von: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Chi tiết nguồn vốn (Ngân sách xã)
    linh_vuc:Mapped[str] = mapped_column(String(50)) # Lĩnh vực: Xây lắp, Hàng hóa...
    hinh_thuc_lua_chon_nha_thau: Mapped[Optional[str]] = mapped_column(String(255), nullable=True) # Chào hàng cạnh tranh
    loai_hop_dong: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # Trọn gói
    trong_nuoc_hoac_quoc_te: Mapped[bool] = mapped_column(Boolean, default=True) # Trong nước
    phuong_thuc_lua_chon_nha_thau: Mapped[Optional[str]] = mapped_column(String(255), nullable=True) # Một giai đoạn một túi hồ sơ
    thoi_gian_thuc_hien_goi_thau: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # 10 ngày
    goi_thau_co_nhieu_phan_lo: Mapped[bool] = mapped_column(Boolean, default=False) # Gói thầu có nhiều phần/lô (Không)
     # --- Cách thức dự thầu ---
    hinh_thuc_du_thau: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # Qua mạng
    dia_diem_phat_hanh_e_hsmt: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Địa điểm phát hành e-HSMT
    chi_phi_nop: Mapped[Optional[float]] = mapped_column(Numeric(30, 2), nullable=True) # 220.000 VND
    dia_diem_nhan_e_hsdt: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Địa điểm nhận e-HSDT
    dia_diem_thuc_hien_goi_thau: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Xã Thanh Liêm, Tỉnh Ninh Bình
    
    # --- Thông tin dự thầu (Thời gian & Đảm bảo) ---
    thoi_diem_dong_thau: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True) # 16/12/2025 09:00
    thoi_diem_mo_thau: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    dia_diem_mo_thau: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    hieu_luc_hsdt: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # 120 ngày
    so_tien_dam_bao_du_thau: Mapped[Optional[float]] = mapped_column(Numeric(30, 2), nullable=True) # 10.000.000 VND
    hinh_thuc_dam_bao_du_thau: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Cam kết
    loai_cong_trinh: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # (Công trình xây dựng dân dụng)
    
    # --- Quyết định phê duyệt (Của TBMT) ---
    so_quyet_dinh_phe_duyet: Mapped[Optional[str]] = mapped_column(String(100), nullable=True) # 16-QĐ/VPĐU
    ngay_phe_duyet: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True) # 05/12/2025
    co_quan_ban_hanh_quyet_dinh: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    quyet_dinh_phe_duyet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    duong_dan_goi_thau: Mapped[Optional[str]] = mapped_column(Text, nullable=True) # Link gói thầu trên cổng TBMT
    trang_thai: Mapped[PackageStatus] = mapped_column(Enum(PackageStatus), default=PackageStatus.NEW, nullable=False)
    
    created_at:Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Quan hệ
    ke_hoach_goc: Mapped["KeHoachLuaChonNhaThau"] = relationship(back_populates="ds_goi_thau")
    
class BiddingPackageFile(Base): # [cite: 183]
    __tablename__ = "bidding_package_files"
    
    file_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hsmt_id: Mapped[int] = mapped_column(Integer, ForeignKey("bidding_packages.hsmt_id"))
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(100)) # HSMT, Phụ lục, Bản vẽ...
    upload_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    file_path: Mapped[str] = mapped_column(String(500)) # Đường dẫn lưu trữ file

class KeHoachLuaChonNhaThau(Base):
    __tablename__ = "ke_hoach_lua_chon_nha_thau"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # Thông tin định danh KHLCNT
    ma_khlcnt: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    ten_khlcnt: Mapped[Optional[str]] = mapped_column(Text)
    phien_ban: Mapped[Optional[str]] = mapped_column(String(10), default='00')
    trang_thai: Mapped[Optional[str]] = mapped_column(String(50))
    
    # Thông tin dự án
    da_du_an: Mapped[Optional[bool]] = mapped_column(Boolean, default=False) # True/False
    ten_du_an: Mapped[Optional[str]] = mapped_column(Text)
    muc_tieu_dau_tu: Mapped[Optional[str]] = mapped_column(Text)
    chu_dau_tu: Mapped[Optional[str]] = mapped_column(String(255))
    so_luong_goi_thau: Mapped[Optional[int]] = mapped_column(Integer)
    
    # Chi tiết thực hiện
    thoi_gian_thuc_hien: Mapped[Optional[str]] = mapped_column(String(50))
    nhom_du_an: Mapped[Optional[str]] = mapped_column(String(50))
    hinh_thuc_quan_ly: Mapped[Optional[str]] = mapped_column(String(255))
    su_dung_von_oda: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    dia_diem_thuc_hien: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Tài chính
    # DECIMAL(18, 0) trong SQL map sang Numeric trong Python
    tong_muc_dau_tu: Mapped[Optional[int]] = mapped_column(Numeric(18, 0)) 
    nguon_von_dau_tu: Mapped[Optional[str]] = mapped_column(String(255))
    tien_bang_chu: Mapped[Optional[str]] = mapped_column(Text)
    
    # Thông tin quyết định phê duyệt
    so_quyet_dinh: Mapped[Optional[str]] = mapped_column(String(50))
    ngay_phe_duyet: Mapped[Optional[date]] = mapped_column(Date)
    co_quan_ban_hanh: Mapped[Optional[str]] = mapped_column(String(255))
    file_quyet_dinh: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Meta data (Tự động lấy thời gian hiện tại)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    
    ds_goi_thau: Mapped[List["BiddingPackage"]] = relationship(back_populates="ke_hoach_goc")




