[Bước này chỉ thực hiện cho GADM. OSM tui sẽ xử lý bằng cách đẩy nó lên PostGIS]
Bước kiểm tra đầu tiên: 

thang@DESKTOP-J0VFL9U:~$ jps


62 Jps
Start service ssh trước 

thang@DESKTOP-J0VFL9U:~$ sudo service ssh start
[sudo] password for thang:


 * Starting OpenBSD Secure Shell server sshd                                                                     [ OK ]
Start các daemons của hadoop

thang@DESKTOP-J0VFL9U:~$ ~/hadoop/sbin/start-dfs.sh


Starting namenodes on [localhost]
Starting datanodes
Starting secondary namenodes [DESKTOP-J0VFL9U]
Kiểm tra lại
thang@DESKTOP-J0VFL9U:~$ jps
1120 Jps
881 SecondaryNameNode
551 NameNode
671 DataNode
Tạo thư mục trên local system (WSL) (Quy trình của tui là up lên local system, xong đó tạo hdfs rồi mới up lên từ local system lên hdfs)

thang@DESKTOP-J0VFL9U:~$ mkdir -p ~/bronze_staging/gadm
mkdir -p ~/bronze_staging/osm

Kiểm tra lại
thang@DESKTOP-J0VFL9U:~$ ls -la ~/bronze_staging/
total 16
drwxr-xr-x  4 thang thang 4096 Apr 27 16:20 .
drwxr-x--- 15 thang thang 4096 Apr 27 16:20 ..
drwxr-xr-x  2 thang thang 4096 Apr 27 16:20 gadm
drwxr-xr-x  2 thang thang 4096 Apr 27 16:20 osm
Tạo bản copy các file dữ liệu gốc qua đường dẫn local system mà tui set (Thay đổi đường link) - Chỉ tạo GADM

thang@DESKTOP-J0VFL9U:~$ cp "/mnt/c/Users/Thinkpad T495/Documents/SCHOOL/Big Data/Phần đồ án/Monkuu0602/gadm41/gadm41_VNM.gpkg" ~/bronze_staging/gadm/
thang@DESKTOP-J0VFL9U:~$ cp "/mnt/c/Users/Thinkpad T495/Documents/SCHOOL/Big Data/Phần đồ án/Monkuu0602/gadm41_XPI.gpkg" ~/bronze_staging/gadm/
thang@DESKTOP-J0VFL9U:~$ cp "/mnt/c/Users/Thinkpad T495/Documents/SCHOOL/Big Data/Phần đồ án/Monkuu0602/gadm41_XSP.gpkg" ~/bronze_staging/gadm/


Chuyển đổi .gpkg sang .parquet bằng GeoPandas 
Tạo một script Python tên là convert_to_parquet.py: 
cd ~
cat << 'EOF' > ~/bronze_staging/gadm/convert_to_parquet.py
import geopandas as gpd
import warnings
warnings.filterwarnings("ignore")

print("⏳ Bắt đầu trích xuất GPKG sang GeoParquet...")
base_dir = "/home/thang/bronze_staging/gadm"

# 1. Xử lý Đất liền Việt Nam (VNM) - Lấy đủ 4 cấp (0, 1, 2, 3)
print("-> Đang cắt lớp Đất liền (VNM)...")
gpd.read_file(f"{base_dir}/gadm41_VNM.gpkg", layer='ADM_ADM_0').to_parquet(f"{base_dir}/vnm_0.parquet")
gpd.read_file(f"{base_dir}/gadm41_VNM.gpkg", layer='ADM_ADM_1').to_parquet(f"{base_dir}/vnm_1.parquet")
gpd.read_file(f"{base_dir}/gadm41_VNM.gpkg", layer='ADM_ADM_2').to_parquet(f"{base_dir}/vnm_2.parquet")
gpd.read_file(f"{base_dir}/gadm41_VNM.gpkg", layer='ADM_ADM_3').to_parquet(f"{base_dir}/vnm_3.parquet")

# 2. Xử lý Quần đảo (XPI, XSP) - Chỉ có duy nhất cấp 0
print("-> Đang xử lý Quần đảo...")
gpd.read_file(f"{base_dir}/gadm41_XPI.gpkg", layer='ADM_ADM_0').to_parquet(f"{base_dir}/xpi_0.parquet")
gpd.read_file(f"{base_dir}/gadm41_XSP.gpkg", layer='ADM_ADM_0').to_parquet(f"{base_dir}/xsp_0.parquet")

print("✅ Đã tạo xong 6 file Parquet (bao gồm cả lớp 0 của VNM)!")
EOF

Tiếp theo, cài đặt thư viện pyarrow. Đây là dependency bắt buộc để GeoPandas có thể thực thi lệnh .to_parquet():
pip install pyarrow



Kết quả: 48.8/48.8 MB 6.1 MB/s eta 0:00:00
Installing collected packages: pyarrow
Successfully installed pyarrow-24.0.0
Sau khi cài đặt xong pyarrow, tiến hành thực thi script:

thang@DESKTOP-J0VFL9U:~$ python3 ~/bronze_staging/gadm/convert_to_parquet.py


Kết quả: ⏳ Bắt đầu trích xuất GPKG sang GeoParquet...
-> Đang cắt lớp Đất liền (VNM)...
-> Đang xử lý Quần đảo...
✅ Đã tạo xong 6 file Parquet (bao gồm cả lớp 0 của VNM)!


Tạo thư mục trên hdfs để đẩy 

thang@DESKTOP-J0VFL9U:~$ hdfs dfs -mkdir -p /user/thang/bronze/gadm
thang@DESKTOP-J0VFL9U:~$ hdfs dfs -mkdir -p /user/thang/bronze/osm


Kiểm tra lại thư mục đã tạo
thang@DESKTOP-J0VFL9U:~$ hdfs dfs -ls /user/thang/bronze/
Found 2 items
drwxr-xr-x   - thang supergroup          0 2026-04-27 16:29 /user/thang/bronze/gadm
drwxr-xr-x   - thang supergroup          0 2026-04-27 16:29 /user/thang/bronze/osm
Đẩy các file GADM .parquet vừa tạo lên HDFS:
hdfs dfs -put -f ~/bronze_staging/gadm/*.parquet /user/thang/bronze/gadm/

Kiểm tra lại đẩy thành công chưa
thang@DESKTOP-J0VFL9U:~$ hdfs dfs -ls -h /user/thang/bronze/gadm/
Found 6 items
-rw-r--r--   1 thang supergroup    726.1 K 2026-04-28 19:41 /user/thang/bronze/gadm/vnm_0.parquet
-rw-r--r--   1 thang supergroup      1.4 M 2026-04-28 19:41 /user/thang/bronze/gadm/vnm_1.parquet
-rw-r--r--   1 thang supergroup      3.1 M 2026-04-28 19:41 /user/thang/bronze/gadm/vnm_2.parquet
-rw-r--r--   1 thang supergroup      8.2 M 2026-04-28 19:41 /user/thang/bronze/gadm/vnm_3.parquet
-rw-r--r--   1 thang supergroup     22.0 K 2026-04-28 19:41 /user/thang/bronze/gadm/xpi_0.parquet
-rw-r--r--   1 thang supergroup     10.9 K 2026-04-28 19:41 /user/thang/bronze/gadm/xsp_0.parquet

