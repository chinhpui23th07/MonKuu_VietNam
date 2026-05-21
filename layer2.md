1. Cập nhật hệ thống và cài đặt Pip
sudo apt update
sudo apt install python3-pip -y

2. Cài đặt hệ sinh thái Data Science & GIS 
pip3 install jupyter 

(Tải xong thì có thể bị lỗi này 
Nhấn jupyter --version thì ra lỗi:
Command 'jupyter' not found, but can be installed with:
sudo apt install jupyter-core
Xử lý lỗi
thang@DESKTOP-J0VFL9U:~$ echo 'export PATH=$PATH:/home/thang/.local/bin' >> ~/.bashrc
thang@DESKTOP-J0VFL9U:~$ source ~/.bashrc
thang@DESKTOP-J0VFL9U:~$ jupyter --version
Selected Jupyter core packages...
IPython          : 8.39.0
ipykernel        : 7.2.0
ipywidgets       : 8.1.8
jupyter_client   : 8.8.0
jupyter_core     : 5.9.1
jupyter_server   : 2.17.0
jupyterlab       : 4.5.6
nbclient         : 0.10.4
nbconvert        : 7.17.1
nbformat         : 5.10.4
notebook         : 7.5.5
qtconsole        : not installed
traitlets        : 5.14.3
)
Vào  nano ~/spark/conf/spark-env.sh
Chèn vào ở cuối (Cái này vì tui là WSL không có GUI nên sẽ cần no-browser và ip = 0.0.0.0 - không chỉ các tiến trình trong WSL thấy được jupyter mà cả Chrome đều có thể thấy được)
export PYSPARK_PYTHON=python3
export PYSPARK_DRIVER_PYTHON=jupyter
export PYSPARK_DRIVER_PYTHON_OPTS='notebook --no-browser --ip=0.0.0.0'
Vì ip = 0.0.0.0 có thể khiến cho các tiến trình khác thấy được nên cần set password để tránh việc bị xem jupyter: jupyter notebook password
Tiếp tục việc tải:

pip3 install pyspark==4.1.1
pip3 install apache-sedona==1.9.0
pip3 install geopandas



-Tải JAR files (SHADED version):

cd ~/spark/jars/
# Driver JDBC cho PostgreSQL 
wget https://jdbc.postgresql.org/download/postgresql-42.6.0.jar 
# Các thư viện lõi của Apache Sedona wget https://repo1.maven.org/maven2/org/apache/sedona/sedona-spark-shaded-4.0_2.13/1.9.0/sedona-spark-shaded-4.0_2.13-1.9.0.jar
wget https://repo1.maven.org/maven2/org/datasyslab/geotools-wrapper/1.9.0-33.5/geotools-wrapper-1.9.0-33.5.jar


-Để tránh việc phải khai báo thư viện mỗi khi viết code, chúng ta cấu hình cho Spark nạp sẵn các file JAR này vào bộ nhớ và kích hoạt bộ nén Kryo ngay từ lúc khởi động.
Cấu hình ~/spark/conf/spark-defaults.conf (Lệnh nano ~/spark/conf/spark-defaults.conf này là tạo file config mới luôn, vì spark chỉ cho template để người dùng tự mặc định cấu hình riêng, tui thì không dùng file template vì nó cập nhật khi upgrade Spark)

spark.serializer                 org.apache.spark.serializer.KryoSerializer
spark.kryo.registrator           org.apache.sedona.core.serde.SedonaKryoRegistrator
spark.jars                       /home/thang/spark/jars/sedona-spark-shaded-4.0_2.13-1.9.0.jar,/home/thang/spark/jars/geotools-wrapper-1.9.0-33.5.jar,/home/thang/spark/jars/postgresql-42.6.0.jar

-Cấu hình postgresql:
Truy cập vào C:\Program Files\PostgreSQL\18\data (Có thể khác phiên bản hoặc khác folder chứa tiến trình)
Chỉnh sửa postgresql.conf:
Tìm dòng có chữ `listen_addresses` (thường nằm ở phần "Connection Settings"). Nếu listen_addresses = ‘*’
Chỉnh sửa pg_hba.conf
Thêm vào cuối file: # Cho phép kết nối từ mọi IP (bao gồm WSL2) 
host    all             all             0.0.0.0/0               scram-sha-256

-Sau đó nhấn: pyspark





