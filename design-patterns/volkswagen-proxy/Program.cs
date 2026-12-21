using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace VolkswagenProxyProgram;

public interface IMediaResource
{
    string GetInfo();
    void Show();
}

public class RealMediaResource : IMediaResource
{
    private readonly string _title;
    private readonly string _filePath;
    private string _content = string.Empty;

    public RealMediaResource(string title, string filePath)
    {
        _title = title;
        _filePath = filePath;
        Load();
    }

    private void Load()
    {
        Console.WriteLine($"[RealMediaResource] Загружаем файл {_filePath}");
        if (File.Exists(_filePath))
        {
            _content = File.ReadAllText(_filePath, Encoding.UTF8);
        }
        else
        {
            _content = $"[DEMO] История модели {_title}: демонстрационные данные загружены вместо отсутствующего файла.";
        }
    }

    public string GetInfo() => $"Реальный ресурс: {_title}";

    public void Show()
    {
        Console.WriteLine($"--- {_title} ---");
        Console.WriteLine(_content);
    }
}

public class MediaResourceProxy : IMediaResource
{
    private readonly string _title;
    private readonly string _filePath;
    private RealMediaResource? _realResource;

    public MediaResourceProxy(string title, string filePath)
    {
        _title = title;
        _filePath = filePath;
    }

    public string GetInfo() => $"{_title} [Proxy: файл будет загружен при первом просмотре]";

    public void Show()
    {
        if (_realResource == null)
        {
            Console.WriteLine($"[Proxy] Первое обращение: создаём RealMediaResource для {_title}");
            _realResource = new RealMediaResource(_title, _filePath);
        }
        else
        {
            Console.WriteLine($"[Proxy] Повторное обращение: используем объект из кэша для {_title}");
        }
        _realResource.Show();
    }
}

public class VolkswagenModelCard
{
    public string Name { get; }
    public IMediaResource Media { get; }

    public VolkswagenModelCard(string name, IMediaResource media)
    {
        Name = name;
        Media = media;
    }
}

public static class Program
{
    public static void Main()
    {
        Console.OutputEncoding = Encoding.UTF8;
        List<VolkswagenModelCard> catalog = new()
        {
            new VolkswagenModelCard("Volkswagen Golf", new MediaResourceProxy("Volkswagen Golf", "media/golf.txt")),
            new VolkswagenModelCard("Volkswagen Beetle", new MediaResourceProxy("Volkswagen Beetle", "media/beetle.txt")),
            new VolkswagenModelCard("Unknown Concept", new MediaResourceProxy("Unknown Concept", "media/missing.txt"))
        };

        Console.WriteLine("=== Исторический справочник Volkswagen ===");
        Console.WriteLine("Каталог:");
        foreach (var card in catalog)
            Console.WriteLine(card.Media.GetInfo());

        Console.WriteLine();
        catalog[0].Media.Show();
        Console.WriteLine();
        catalog[0].Media.Show();
        Console.WriteLine();
        catalog[2].Media.Show();
    }
}
