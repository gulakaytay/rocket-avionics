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
