# rocket-avionics

Bir roket uçuş bilgisayarının yazılımı: **sahte sensörler**, sensörleri birleştiren bir **Kalman filtresi**
ve paraşütü tam zamanında açan, **güvenlik kilitli bir karar mantığı**. Uçuşlar
[rocket-sim](https://github.com/gulakaytay/rocket-sim) ile simüle edilir.

## Problem

Uçuş bilgisayarının en kritik görevi, roketin **tepe noktasını** yakalayıp sürüklenme paraşütünü açmaktır.
Erken açılırsa roket hâlâ hızla yükselirken paraşüt yırtılır.

En basit yöntem, yani "barometre bir öncekinden düşükse tepedeyiz" demek, işe yaramaz:

- **Gürültü:** 100 Hz'de iki okuma arasında roket ~1 m yükselir; barometre gürültüsü ±1,5 m. Gürültü tek başına sahte "düşüşler" üretir.
- **Mach tuzağı:** Ses hızına yakın uçarken roketin etrafındaki basınç bozulur. Roket yavaşlayıp ses hızı sınırının altına inerken barometre, roket 270 m/s ile yükseldiği hâlde ani bir irtifa kaybı gösterir.

## Sonuç: 100 uçuş

Her uçuşta sensör gürültüsü, sürükleme katsayısı (±%5) ve kütle (±%2) rastgele değişti. Tepe noktaları 2804-3145 m arasında.

| | Naif algoritma | Uçuş bilgisayarı |
|---|---:|---:|
| Başarılı açılış (tepeden sonra ≤ 1 s, hız ≤ 10 m/s) | **0 / 100** | **100 / 100** |
| Paraşüt açılışı, tepe noktasına göre | ortalama 23,5 s **önce** | 68-113 ms **sonra** |
| En kötü irtifa kaybı | | 6 cm |
| Yedek zamanlayıcıya kalma | | 0 kez |

![Monte Carlo](figures/monte_carlo.png)

## Nasıl çalışıyor?

```
rocket-sim (gerçeği bilir)          rocket-avionics (rokette çalışan yazılım)
┌───────────────────────┐          ┌──────────────────────────────────────────┐
│ roketi uçurur          │ gerçek   │ sensors.py   barometre + ivmeölçer        │
│ irtifa, hız, ivme      │ ───────► │              (gürültü, kayma, Mach hatası)│
└───────────────────────┘          │                  │ yalnızca sensör okumaları│
                                   │                  ▼                         │
                                   │ kalman.py    irtifa, hız, ivmeölçer kayması│
                                   │                  ▼                         │
                                   │ apogee.py    durum makinesi + kilitler     │
                                   └──────────────────────────────────────────┘
                                   evaluate.py: kararları gerçekle karşılaştırır
```

**Temel kural:** Uçuş yazılımı (`kalman.py`, `apogee.py`) roketin gerçek durumunu asla görmez, yalnızca
sensörleri okur. Gerçeğe yalnızca `evaluate.py` bakar. Bir test, `kalman.py`'nin simülatörün sonucunu
içe aktarmadığını kontrol eder.

### 1. Sensörler (`sensors.py`)

| Sensör | Kusurlar |
|---|---|
| Barometre, 100 Hz | ±1,5 m gürültü; Mach 0,8'de ~80 m'lik keskin hata (basit bir senaryo modeli) |
| İvmeölçer, 100 Hz | ±0,05 g gürültü, 0,02 g sabit kayma, ±16 g'de doyma |

### 2. Kalman filtresi (`kalman.py`)

Üç durumlu doğrusal Kalman filtresi: **[irtifa, hız, ivmeölçer kayması]**.

- **Tahmin:** İvmeölçer okumasıyla (`a = ivmeölçer − kayma − g`) fizik kurallarına göre ileri gider.
- **Düzeltme:** Barometreyle tahmini düzeltir; Kalman kazancı "kime ne kadar güvenelim?" sorusunu cevaplar.
- **Mach kilidi:** Tahmini hız 220 m/s'nin üstündeyken barometreyi yok sayar.

| | Ham barometre | Kalman |
|---|---:|---:|
| İrtifa hatası (RMS) | 7,1 m | **0,16 m** |
| Hız hatası (RMS) | (hız sensörü yok) | **0,10 m/s** |
| İvmeölçer kayması | bilinmiyor | %0,2 hatayla tahmin |

Hiçbir sensör hızı ya da ivmeölçerin kaymasını ölçmüyor; filtre ikisini de dolaylı olarak buluyor.

![Mach tuzağı](figures/mach_trap.png)

Kilitsiz bir Kalman filtresi barometrenin yalanına inanır ve 100 m'ye varan hata biriktirir.
Mach kilidi bu 4 saniyelik sürede yalnızca ivmeölçerle gider; irtifa hatası en fazla 1,2 m olur.

![Hız tahmini](figures/velocity_estimate.png)

### 3. Karar mantığı (`apogee.py`)

```
RAMPADA ──(ivme > 3 g, 0,05 s)──► MOTOR YANIYOR ──(hissedilen ivme < 0)──► SÜZÜLÜYOR
SÜZÜLÜYOR ──(tahmini hız < 0, 0,1 s, Mach kilidi altında)──► SÜRÜKLENME PARAŞÜTÜ
          └─(yedek zamanlayıcı: kalkıştan 30 s sonra)──────►
SÜRÜKLENME PARAŞÜTÜ ──(tahmini irtifa < 500 m, 0,1 s)──► ANA PARAŞÜT
```

- Motor yanarken tepe noktası kontrolü yapılmaz.
- Kararlar tek bir okumaya değil, art arda okumalara dayanır.
- Sensörler bozulursa yedek zamanlayıcı devreye girer.

## Sınırlar

- **Mach hatası basit bir senaryo modeli:** Gerçek basınç bozulması rokete ve sensörün yerine göre değişir.
- **Açık döngü:** Uçuş bilgisayarı karar verir ama simülasyondaki roket kendi ideal mantığıyla paraşüt açar. Kapalı döngüde simülasyon bu kararı dinlerdi.
- **1 boyutlu:** Roketin yalpalaması, ivmeölçerin eksen hataları ve rüzgar yok.
- **Mach kilidi eşiği (220 m/s)** bu roket için seçildi; daha hızlı roketlerde yeniden ayarlanmalı.

## Çalıştırma

`rocket-sim` bu reponun **yanına** klonlanmalı:

```
projects/
├── rocket-sim/
└── rocket-avionics/
```

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt      # rocket-sim'i ../rocket-sim'den düzenlenebilir olarak kurar

python run.py --runs 20              # hızlı deneme
python run.py                        # 100 uçuş, ~9 dakika
python -m pytest                     # 30 test
```

Terimler için: [docs/SOZLUK.md](docs/SOZLUK.md)
