// 시험대 기록 저장소 — 레이아웃·설정·키-값 읽기/쓰기와 로그 싱크 호출을 기록하고 실제 파일은 임시 --data-dir 아래에만 쓴다(B14 D3·AC-449)
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using xkxk.frameworks.ui.data.Layout;
using xkxk.frameworks.ui.data.Logging;

namespace xkxk.frameworks.ui.testbed.Samples;

/// <summary>
/// <c>ConfigureStorage</c> 교체 실측용 저장소다. 공개 저장소 계약(<see cref="ILayoutStore"/>·<see cref="IKeyValueStore"/>·<see cref="ILogSink"/>)을
/// 구현하고 모든 읽기·쓰기 호출을 기록한다.
/// </summary>
/// <remarks>
/// <para>파일은 <c>&lt;data-dir&gt;/testbed_recording/</c> 아래에만 쓴다. data-dir 이 없거나 사용자 데이터 폴더(LocalApplicationData 의 xkxk 아래)를
/// 가리키면 파일을 쓰지 않고 메모리에만 둔다(사용자 데이터 폴더 무접촉).</para>
/// <para>기록 한 줄 형식(<see cref="RecordFileName"/>): <c>시각(ISO 8601)\t태그\t동작\t키\t길이</c>. 태그는 layout·settings·kv, 동작은 load·save·get·set·delete.</para>
/// <para>정적 가변 상태는 없다. <see cref="Settings"/> 는 같은 기록부·폴더를 공유하는 설정 저장소(파일 <see cref="SettingsFileName"/>)다.</para>
/// </remarks>
public sealed class TestbedRecordingStore : ILayoutStore, IKeyValueStore, ILogSink
{
    /// <summary>data-dir 아래 하위 폴더 이름.</summary>
    public const string FolderName = "testbed_recording";

    /// <summary>레이아웃 JSON 파일 이름.</summary>
    public const string LayoutFileName = "layout.json";

    /// <summary>설정 JSON 파일 이름(<see cref="Settings"/>).</summary>
    public const string SettingsFileName = "settings.json";

    /// <summary>호출 기록 파일 이름.</summary>
    public const string RecordFileName = "recording.log";

    /// <summary>로그 싱크 출력 파일 이름.</summary>
    public const string LogFileName = "log.txt";

    /// <summary>키-값 파일 하위 폴더 이름.</summary>
    public const string KeyValueFolderName = "kv";

    private readonly Recorder _recorder;
    private readonly string _tag;
    private readonly string? _filePath;
    private readonly SemaphoreSlim _fileGate = new(1, 1);
    private readonly MemoryLayoutStore _memoryLayout = new();
    private readonly IKeyValueStore _keyValues;
    private TestbedRecordingStore? _settings;

    /// <summary>레이아웃 저장소를 만든다.</summary>
    /// <param name="dataDir">임시 data-dir. null·빈 값·사용자 데이터 폴더면 메모리 전용이 된다.</param>
    public TestbedRecordingStore(string? dataDir)
        : this(new Recorder(SafeFolder(dataDir)), "layout", LayoutFileName)
    {
    }

    private TestbedRecordingStore(Recorder recorder, string tag, string fileName)
    {
        _recorder = recorder;
        _tag = tag;
        _filePath = recorder.Folder is null ? null : Path.Combine(recorder.Folder, fileName);
        _keyValues = recorder.Folder is null
            ? new MemoryKeyValueStore()
            : new FileKeyValueStore(Path.Combine(recorder.Folder, KeyValueFolderName));
    }

    /// <summary>기록 파일이 있는 폴더. 메모리 전용이면 null.</summary>
    public string? Folder => _recorder.Folder;

    /// <summary>실제 파일에 쓰는지 여부.</summary>
    public bool IsFileBacked => _recorder.Folder is not null;

    /// <summary>지금까지 기록된 호출 수(레이아웃·설정·키-값 합계).</summary>
    public int RecordCount => _recorder.Count;

    /// <summary>로그 싱크로 받은 로그 항목 수.</summary>
    public int LogCount => _recorder.LogCount;

    /// <summary>기록된 호출 줄의 사본(최신이 뒤).</summary>
    public IReadOnlyList<string> Records => _recorder.Snapshot();

    /// <summary>호출이 기록될 때마다 알린다(기록한 스레드에서 불린다).</summary>
    public event Action? Recorded
    {
        add => _recorder.Recorded += value;
        remove => _recorder.Recorded -= value;
    }

    /// <summary>같은 폴더·기록부를 쓰는 UI 설정 저장소(<c>UiStorageOptions.SettingsStore</c> 용). 처음 읽을 때 만든다.</summary>
    public TestbedRecordingStore Settings
    {
        get
        {
            lock (_recorder.Gate)
            {
                return _settings ??= new TestbedRecordingStore(_recorder, "settings", SettingsFileName);
            }
        }
    }

    /// <inheritdoc />
    public async Task SaveAsync(string json)
    {
        ArgumentNullException.ThrowIfNull(json);
        if (_filePath is null)
        {
            await _memoryLayout.SaveAsync(json).ConfigureAwait(false);
        }
        else
        {
            await _fileGate.WaitAsync().ConfigureAwait(false);
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(_filePath)!);
                var temp = _filePath + ".tmp";
                await File.WriteAllTextAsync(temp, json, new UTF8Encoding(false)).ConfigureAwait(false);
                File.Move(temp, _filePath, overwrite: true);
            }
            finally
            {
                _fileGate.Release();
            }
        }

        _recorder.Record(_tag, "save", string.Empty, json.Length);
    }

    /// <inheritdoc />
    public async Task<string?> LoadAsync()
    {
        string? json;
        if (_filePath is null)
        {
            json = await _memoryLayout.LoadAsync().ConfigureAwait(false);
        }
        else
        {
            await _fileGate.WaitAsync().ConfigureAwait(false);
            try
            {
                json = File.Exists(_filePath) ? await File.ReadAllTextAsync(_filePath, Encoding.UTF8).ConfigureAwait(false) : null;
            }
            finally
            {
                _fileGate.Release();
            }
        }

        _recorder.Record(_tag, "load", string.Empty, json?.Length ?? -1);
        return json;
    }

    /// <inheritdoc />
    public async Task<string?> GetAsync(string key)
    {
        var value = await _keyValues.GetAsync(key).ConfigureAwait(false);
        _recorder.Record("kv", "get", key, value?.Length ?? -1);
        return value;
    }

    /// <inheritdoc />
    public async Task SetAsync(string key, string value)
    {
        await _keyValues.SetAsync(key, value).ConfigureAwait(false);
        _recorder.Record("kv", "set", key, value?.Length ?? -1);
    }

    /// <inheritdoc />
    public async Task DeleteAsync(string key)
    {
        await _keyValues.DeleteAsync(key).ConfigureAwait(false);
        _recorder.Record("kv", "delete", key, 0);
    }

    /// <inheritdoc />
    public void Write(in PdLogEntry entry) => _recorder.Log(entry.ToString());

    /// <summary>data-dir 이 쓸 수 있는 임시 폴더면 기록 폴더 경로, 아니면 null(메모리 전용).</summary>
    private static string? SafeFolder(string? dataDir)
    {
        if (string.IsNullOrWhiteSpace(dataDir))
        {
            return null;
        }

        try
        {
            var full = Path.GetFullPath(dataDir);
            var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (!string.IsNullOrEmpty(local))
            {
                // 사용자 데이터 폴더(%LOCALAPPDATA%\xkxk 아래)는 어떤 경우에도 쓰지 않는다.
                var user = Path.TrimEndingDirectorySeparator(Path.GetFullPath(Path.Combine(local, "xkxk")));
                var cmp = OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
                if (full.Equals(user, cmp) || full.StartsWith(user + Path.DirectorySeparatorChar, cmp))
                {
                    return null;
                }
            }

            return Path.Combine(full, FolderName);
        }
        catch (Exception)
        {
            return null;
        }
    }

    /// <summary>레이아웃·설정 저장소가 함께 쓰는 기록부. 기록 파일 쓰기 실패는 삼킨다(시험 보조라 기동을 막지 않는다).</summary>
    private sealed class Recorder
    {
        private readonly List<string> _lines = new();

        public Recorder(string? folder) => Folder = folder;

        public object Gate { get; } = new();

        public string? Folder { get; }

        public int Count { get { lock (Gate) { return _lines.Count; } } }

        public int LogCount { get; private set; }

        public event Action? Recorded;

        public IReadOnlyList<string> Snapshot()
        {
            lock (Gate)
            {
                return _lines.ToArray();
            }
        }

        public void Record(string tag, string op, string key, int length)
        {
            var line = $"{DateTimeOffset.Now:o}\t{tag}\t{op}\t{key}\t{length}";
            lock (Gate)
            {
                _lines.Add(line);
                Append(RecordFileName, line);
            }

            Recorded?.Invoke();
        }

        public void Log(string line)
        {
            try
            {
                lock (Gate)
                {
                    LogCount++;
                    Append(LogFileName, line);
                }
            }
            catch (Exception)
            {
                // ILogSink 계약: 예외를 밖으로 내지 않는다.
            }
        }

        private void Append(string fileName, string line)
        {
            if (Folder is null)
            {
                return;
            }

            try
            {
                Directory.CreateDirectory(Folder);
                File.AppendAllText(Path.Combine(Folder, fileName), line + "\n", new UTF8Encoding(false));
            }
            catch (Exception)
            {
                // 기록 파일 실패는 메모리 기록으로 대신한다.
            }
        }
    }
}
