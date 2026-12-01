# Sözlük

Simülatörle ilgili terimler (RASP, ISA, RK4, Mach, Cd…) için: [rocket-sim/docs/SOZLUK.md](https://github.com/gulakaytay/rocket-sim/blob/main/docs/SOZLUK.md)

## Aviyonik ve sensörler

| Terim | Açılımı / İngilizcesi | Anlamı |
|---|---|---|
| **Aviyonik** | avionics = *aviation + electronics* | Hava aracının elektronik sistemleri: uçuş bilgisayarı, sensörler, iletişim. |
| **Uçuş bilgisayarı** | flight computer | Rokette çalışan, sensörleri okuyup karar veren (ör. paraşüt açan) küçük bilgisayar. Roketin gerçek durumunu bilemez, sadece sensörlerini okuyabilir. |
| **Barometre** | barometer | Hava basıncını ölçer; basınçtan irtifa hesaplanır. Zamanla kaymaz ama okumaları titrer. |
| **İvmeölçer** | accelerometer | Hissedilen ivmeyi ölçer (yerçekimi hariç). Anlık olarak hassastır ama küçük hataları toplanınca hız tahmini kayar. |
| **Gürültü** | noise | Ölçüme eklenen rastgele titreşim. Ortalaması 0, büyüklüğü standart sapmayla (σ) ifade edilir. |
| **Kayma** | bias | Sensörün sürekli aynı yönde yaptığı küçük hata (kalibrasyon hatası). Gürültü gibi ortalaması 0 değildir, bu yüzden zamanla birikir. |
| **Doyma** | saturation | Sensörün ölçebildiği en büyük değere ulaşması; daha büyük değerler kırpılır (ör. ±16 g). |
| **Örnekleme sıklığı** | sample rate, Hz | Sensörün saniyede kaç kez okunduğu. 100 Hz = saniyede 100 okuma. |
| **Tohum** | seed | Rastgele sayı üretecinin başlangıç değeri. Aynı tohum her seferinde aynı "rastgele" sayıları üretir; sonuçlar tekrarlanabilir olur. |
| **Mach etkisi (barometrede)** | transonic pressure error | Ses hızına yaklaşınca roketin etrafındaki hava sıkışır, basınç sensörü bozuk okur. Roket yavaşlayıp ses hızının altına inerken barometre sahte bir "düşüş" gösterip paraşütü erken açtırabilir. |
| **Tepe noktası tespiti** | apogee detection | Uçuş bilgisayarının "şu an en yüksek noktadayız" kararı. Sürüklenme paraşütü bu kararla açılır. |
| **Naif algoritma** | naive algorithm | En basit, ilk akla gelen yöntem. Bizde: "barometre bir öncekinden düşükse tepedeyiz." Gürültü yüzünden 1. saniyede yanılıyor. |
| **Kalman filtresi** | Kalman filter (Rudolf Kálmán, 1960) | Gürültülü ölçümlerden gerçek durumu tahmin eden algoritma. Her an: tahmin et → ölç → hangisine daha çok güveniyorsan ona yakın harmanla. |
| **Sensör füzyonu** | sensor fusion | Farklı sensörlerin güçlü yanlarını birleştirmek (barometre kaymaz + ivmeölçer hızlı tepki verir). |

## Karar mantığı

| Terim | İngilizcesi | Anlamı |
|---|---|---|
| **Durum makinesi** | state machine | Sistemin belirli durumlarda bulunduğu ve yalnızca tanımlı koşullarla bir durumdan diğerine geçtiği yapı. Bizde: rampada → motor yanıyor → süzülüyor → sürüklenme paraşütü → ana paraşüt. |
| **Güvenlik kilidi** | lockout / inhibit | Belirli bir durumda bir eylemi tamamen yasaklamak (ör. motor yanarken paraşüt açılamaz). |
| **Ardışık doğrulama** | debounce | Tek bir okumaya değil, koşulun art arda birkaç okuma boyunca sürmesine güvenmek. Gürültüden kaynaklı yanlış kararları önler. |
| **Yedek zamanlayıcı** | backup timer | Sensörler bozulursa diye, kalkıştan belirli bir süre sonra paraşütü yine de açan son güvenlik ağı. |
| **Açık döngü** | open-loop | Bizim değerlendirme kurulumumuz: uçuş bilgisayarı karar verir ama simülasyondaki roket bu karara göre değil, kendi ideal mantığına göre paraşüt açar. Kapalı döngüde simülasyon, uçuş bilgisayarının kararını dinlerdi. |
| **Hissedilen ivme ile yanma sonu** | | Motor yanarken ivmeölçer pozitif okur; itki sürüklemenin altına inince negatife döner. Uçuş bilgisayarı motorun bittiğini buradan anlar. |

## Kalman filtresinin parçaları

| Terim | Simge | Anlamı |
|---|---|---|
| **Durum vektörü** | x | Filtrenin tahmin ettiği sayılar. Bizde: [irtifa, hız, ivmeölçer kayması]. |
| **Kovaryans (belirsizlik)** | P | Filtrenin tahminlerinden ne kadar emin olduğu. Köşegendeki değerlerin karekökü "±ne kadar" belirsizlik demek. |
| **Tahmin adımı** | predict | İvmeölçerle fizik kurallarına göre bir adım ileri gitmek. Belirsizlik büyür. |
| **Düzeltme adımı** | update | Barometre okumasıyla tahmini düzeltmek. Belirsizlik küçülür. |
| **İnovasyon (sürpriz)** | innovation | Ölçüm − tahmin. Barometrenin "beklediğimden ne kadar farklı" söylediği. |
| **Kalman kazancı** | K | İnovasyonun ne kadarının tahmine yansıyacağı: "Kime ne kadar güveneyim?" Tahmin belirsizse büyük, ölçüm gürültülüyse küçük. |
| **Süreç gürültüsü** | Q | Tahmin adımının eklediği belirsizlik (ivmeölçer gürültüsü, kaymanın değişebilmesi). |
| **Ölçüm gürültüsü** | R | Barometrenin ne kadar gürültülü olduğu (veri sayfasından: 1,5 m). |
| **Durum geçiş matrisi** | F | "Bir adım sonra durum ne olur?" kuralının matris hâli (h' = h + v·dt…). |
| **Ölçüm matrisi** | H | Sensörün durumun hangi parçasını ölçtüğü. Barometre sadece irtifayı ölçer: [1, 0, 0]. |
| **Gözlemlenebilirlik** | observability | Doğrudan ölçülmeyen bir şeyi dolaylı olarak çıkarabilmek. Hiçbir sensör hızı ya da kaymayı ölçmüyor ama filtre ikisini de buluyor. |
| **Mach kilidi** | Mach lockout / gating | Tahmini hız yüksekken barometreyi yok sayıp sadece ivmeölçerle devam etmek. |
| **Joseph biçimi** | Joseph form | P'yi güncellemenin sayısal olarak kararlı yolu; yuvarlama hatalarında bile P'nin geçerli kalmasını sağlar. |
| **Filtre tutarlılığı** | filter consistency | Filtrenin "ne kadar emin olduğu" (P) ile gerçek hatasının uyuşması. Tutarlı bir filtrede gerçek hata zamanın yalnızca ~%5'inde ±2σ dışına çıkar. Tutarsız (fazla emin) bir filtre yanlış tahminine inat eder. |
| **Monte Carlo** | Monte Carlo method | Bir sistemi rastgelelik içeren çok sayıda denemeyle çalıştırıp sonuçların dağılımına bakmak. Adını Monaco'daki kumarhaneden alır. Bizde: 100 farklı uçuş. |
| **Dağılım analizi** | dispersion analysis | Roketin parametrelerini (Cd, kütle) üretim farklarını temsil edecek şekilde rastgele değiştirerek tasarımın bu farklara dayanıklılığını test etmek. |
