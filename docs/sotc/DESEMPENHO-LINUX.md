# Desempenho no Linux / Linux performance

**Português** · [English](#english)

Medições e mudanças de dezembro de 2026 numa máquina Linux: CachyOS, Ryzen 7 5700G (Zen 3, 8 núcleos,
16 MB de L3), RTX 4070, driver NVIDIA 620.73.04 e 32 GB de RAM. Complementa [SIGUIENTE-LIMITE.md](SIGUIENTE-LIMITE.md)
e [DRAW-REPLAY.md](DRAW-REPLAY.md), que foram medidos no Windows.

## Resumo

| Mudança | Efeito | Estado |
|---|---|---|
| Trava do cache de texturas com `membarrier` | −0,41 ± 0,08 ms/quadro na thread de desenho | ligada |
| Inicialização: importação da memória do jogo serializada com os binds esparsos | ~1 em 12-18 inicializações travava; 0 em 50 depois | ligada |
| `SOTC_DRAWREPLAY=1` (DrawReplay) | −0,55 ± 0,25 ms/quadro; +2 FPS nas cenas pesadas | opcional (desligado por padrão, #488) |
| `SOTC_CP_FAST=1` | não mexe na thread de desenho | não vale a pena |
| Modelo de TLS `initial-exec` | sem efeito medível | revertido |

Antes e depois (DLSS Quality + DLSS-G, limite de 60 FPS, demo de abertura, 42 janelas de 5 s pareadas por cena):
FPS médio 54,4 → 55,7; janelas no limite de 60 FPS 42% → 54%; p99 23,6 → 22,3 ms. Nas cenas pesadas (≥ 4000 comandos
por quadro): **41,2 → 44,3 FPS (+7,5%)**, com 1,9 ms a menos de CPU da thread de desenho por quadro.

## O perfil da thread de desenho no Linux

O perfilador do port (`SOTC_PROFILE`) só existe no Windows. No Linux usei `perf`. Com
`kernel.perf_event_paranoid=2` (o padrão), `perf record` num processo que não é filho só funciona sem pilhas de
kernel:

```bash
perf record -t <tid de shadPS4:GpuDraw> -e cycles:u -F 1999 --call-graph fp --user-callchains -o draw.data -- sleep 30
perf script -i draw.data -F ip,sym,dso | python3 tools/linux/perf_analyze.py <quadros na janela> 1999
```

Cena pesada do deserto (36-51 FPS): **20,3 ms de CPU de usuário por quadro**, mais ~1,1-1,4 ms de kernel
(`/proc/<pid>/task/<tid>/stat`).

| Parte | ms/quadro no Linux | Windows (SIGUIENTE-LIMITE.md) |
|---|---|---|
| operações (`ExecuteBackOp`): binds | 16,8 (10,9 em `BindResources`) | 15,8 |
| cache de texturas (`FindImage`, `ImageDesc`, `MemoLookup`...) | 4,5 | — |
| `ObtainBuffer` / subidas | 2,0 / 1,0 | ~3,6 / 2,1 |
| comandos das threads do jogo (`ProcessCommands`) | **0,46** | 2,6-3,2 |
| leituras de volta | 0,49 | ~1,5 |
| replicador HLE | 0,4-0,8 | 1,15 |

Custos próprios do Linux encontrados:

1. **A trava do cache de texturas** (`ReentrantMutex`) é enviesada para a thread de desenho. No Windows, o lado
   da dona tem só uma barreira do compilador e as outras threads pagam com `FlushProcessWriteBuffers`. No Linux,
   os dois lados faziam um `mfence` completo, um por posse (~5.000 a 24.000 por quadro). Agora o lado que espera usa
   `membarrier(MEMBARRIER_CMD_PRIVATE_EXPEDITED)` e a dona fica só com a barreira do compilador, como no Windows.
   O `perf` atribuía 1,8 ms ao `mfence`, mas o A/B mediu 0,41 ± 0,08 ms (parte da espera se sobrepunha a outro
   trabalho). O lado que espera roda 0,0-0,4 barreiras por quadro, então os IPIs não custam nada.
   `SOTC_TC_MEMBARRIER=0` volta à barreira completa.
2. **`mprotect`** custa ~0,37 µs por chamada (regressão do tempo de kernel por janela: 0,68 ms fixos + 0,37 µs por
   proteção; ~900 proteções por quadro → 0,33 ms). Trocar por userfaultfd (`UFFD_FEATURE_WP_ASYNC` +
   `PAGEMAP_SCAN`) ou soft-dirty economizaria no máximo isso, com um redesenho arriscado do rastreamento de páginas:
   não feito.
3. **`__tls_get_addr`** (0,27 ms de tempo próprio, porque `libbbgpu.so` é compartilhada): o modelo
   `initial-exec` tirou a função do perfil, mas o A/B não mediu diferença (−0,02 ± 0,08 ms). Revertido.

## A trava na inicialização (`SOTC_PC_MEMORY_PREIMPORT`)

Com 24 GB de RAM ou mais, o lançador liga `SOTC_PC_MEMORY=1` e `SOTC_PC_MEMORY_PREIMPORT=1`: os 10 GB do jogo são
importados ao iniciar (159 `vkAllocateMemory` de memória do host em ~3,4 s, numa thread própria). Ao mesmo tempo,
o cache de buffers faz `vkQueueBindSparse` na fila gráfica, e o envio gráfico seguinte espera o tick do bind. No
driver NVIDIA do Linux, esses binds levavam até 1 s para voltar e às vezes nunca terminavam. A fila da GPU parava
~8 s depois de abrir o jogo: todas as threads esperavam a GPU, sem device lost e sem Xid. O relatório mostrava
`SOTC GPU wait: ... sparse binds at 21 of 31`.

| | Inicializações | Travas | Binds lentos (≥ 20 ms) |
|---|---|---|---|
| importação ligada (antes) | ~36 | 3 | 1-3 por inicialização, até 1077 ms |
| `SOTC_PC_MEMORY=0` | 50 | 0 | 0 |
| importação ligada + serialização | 50 | 0 | 0 |

Agora `SotcGuestMemory::ImportBindMutex` envolve cada importação e cada `bindSparse`; a importação demora o mesmo
(3,3-3,4 s). `SOTC_PC_MEMORY_SERIAL=0` desliga a serialização. Também foram acrescentados diagnósticos: um
`vkQueueBindSparse` que falha vai para o registro, e o aviso `SOTC GPU wait` de 5 s mostra o semáforo dos binds.

## Variáveis novas

| Variável | Valor |
|---|---|
| `SOTC_TC_MEMBARRIER=0` | trava do cache de texturas com barreira completa nos dois lados (antes) |
| `SOTC_PC_MEMORY_SERIAL=0` | importação da memória do jogo sem serialização com os binds esparsos (antes) |

## Ferramentas (`tools/linux/`)

- `ab_monitor.py`: A/B dentro da corrida. Segue o registro (`SOTC_FPS=1`), anota cada janela de 5 s com o estado
  ativo e o CPU por quadro (usuário, sistema e total) da thread de desenho, do CP e do recorder (lido de `/proc`), e
  escreve o próximo estado em `BB_TOGGLE_FILE`.
- `ab_analyze.py`: efeito de cada estado por regressão (comandos por quadro e corrida como covariáveis).
- `ab_paired.py`: A/B entre corridas, pareado pelo segundo da cena (a demo de abertura é igual em toda corrida).
- `perf_analyze.py`: resume um perfil de `perf` em categorias e funções, em ms por quadro.
- `hang_dump.py` / `resym.py`: pilhas de todas as threads de um jogo travado **sem ptrace**. `SIGUSR2` via `tgkill`
  aciona o handler `thread_dump` do `bb-probe`, que percorre os frame pointers e agora também varre a pilha em busca
  de endereços de retorno, porque threads paradas na libc (sem frame pointers) cortavam a caminhada. Depois o
  script traduz os endereços com `/proc/<pid>/maps` e `addr2line`.

---

## English

Measurements and changes from December 2026 on a Linux machine: CachyOS, Ryzen 7 5700G (Zen 3, 8 cores, 16 MB
L3), RTX 4070, NVIDIA driver 620.73.04 and 32 GB of RAM. Complements [SIGUIENTE-LIMITE.md](SIGUIENTE-LIMITE.md)
and [DRAW-REPLAY.md](DRAW-REPLAY.md), which were measured on Windows.

### Summary

| Change | Effect | State |
|---|---|---|
| Texture cache lock with `membarrier` | −0.41 ± 0.08 ms per frame on the draw thread | on |
| Start-up: game memory import serialized with sparse binds | ~1 in 12-18 launches hung; 0 in 50 after | on |
| `SOTC_DRAWREPLAY=1` (DrawReplay) | −0.55 ± 0.25 ms per frame; +2 FPS in heavy scenes | optional (off by default, #488) |
| `SOTC_CP_FAST=1` | does not move the draw thread | not worth it |
| `initial-exec` TLS model | no measurable effect | reverted |

Before and after (DLSS Quality + DLSS-G, 60 FPS cap, opening demo, 42 scene-paired 5 s windows): average FPS
54.4 → 55.7; windows at the 60 FPS cap 42% → 54%; p99 23.6 → 22.3 ms. In heavy scenes (≥ 4000 commands per frame):
**41.2 → 44.3 FPS (+7.5%)**, with 1.9 ms less draw thread CPU per frame.

### The draw thread's profile on Linux

The port's profiler (`SOTC_PROFILE`) is Windows only; on Linux use `perf`. With `kernel.perf_event_paranoid=2`
(the default), `perf record` on a process that is not a child only works without kernel call chains:
`perf record -t <tid> -e cycles:u -F 1999 --call-graph fp --user-callchains`, then `tools/linux/perf_analyze.py`.

Heavy desert scene (36-51 FPS): **20.3 ms of user CPU per frame** plus ~1.1-1.4 ms of kernel time. Binds 10.9
ms, texture cache 4.5, `ObtainBuffer` 2.0, uploads 1.0; the game threads' commands only 0.46 ms (2.6-3.2 on Windows),
readbacks 0.49, the HLE replicator 0.4-0.8.

Linux-specific costs found:

1. **The texture cache lock** (`ReentrantMutex`) is biased to the draw thread. On Windows the owner's side has
   only a compiler fence and the other threads pay with `FlushProcessWriteBuffers`. On Linux both sides ran a full
   `mfence`, one per hold (~5,000 to 24,000 per frame). The waiting side now uses
   `membarrier(MEMBARRIER_CMD_PRIVATE_EXPEDITED)` and the owner keeps only a compiler fence, as on Windows. `perf`
   put 1.8 ms on the fence, but A/B measured 0.41 ± 0.08 ms (part of the wait overlapped other work). The waiting
   side runs 0.0-0.4 barriers per frame, so the IPIs cost nothing. `SOTC_TC_MEMBARRIER=0` restores the full fence.
2. **`mprotect`** costs ~0.37 µs per call (regression of kernel time per window: 0.68 ms fixed + 0.37 µs per
   protect; ~900 protects per frame → 0.33 ms). Replacing it with userfaultfd (`UFFD_FEATURE_WP_ASYNC` +
   `PAGEMAP_SCAN`) or soft-dirty would save at most that, for a risky redesign of page tracking: not done.
3. **`__tls_get_addr`** (0.27 ms of self time, because `libbbgpu.so` is shared): the `initial-exec` model removed it
   from the profile, but A/B showed no difference (−0.02 ± 0.08 ms). Reverted.

### The start-up hang (`SOTC_PC_MEMORY_PREIMPORT`)

With 24 GB of RAM or more the launcher turns on `SOTC_PC_MEMORY=1` and `SOTC_PC_MEMORY_PREIMPORT=1`: the game's
10 GB are imported at start (159 host-pointer `vkAllocateMemory` calls in ~3.4 s, on a thread of their own). Meanwhile
the buffer cache issues `vkQueueBindSparse` on the graphics queue, and the next graphics submit waits for the bind's
tick. On the NVIDIA Linux driver those binds took up to 1 s to return and now and then never completed. The GPU
queue stopped ~8 s after start: every thread waited for the GPU, with no device loss and no Xid. The report showed
`SOTC GPU wait: ... sparse binds at 21 of 31`.

Results: import on (before): 3 hangs in ~36 launches, 1-3 slow binds (≥ 20 ms) per launch, up to 1077 ms.
`SOTC_PC_MEMORY=0`: 0 hangs in 50, no slow bind. Import on + serialization: 0 hangs in 50, no slow bind.

`SotcGuestMemory::ImportBindMutex` now wraps each import and each `bindSparse`; the import takes as long as before
(3.3-3.4 s). `SOTC_PC_MEMORY_SERIAL=0` turns the serialization off. Diagnostics were added too: a failed
`vkQueueBindSparse` is logged, and the 5 s `SOTC GPU wait` report shows the binds' semaphore.

### New variables

| Variable | Value |
|---|---|
| `SOTC_TC_MEMBARRIER=0` | texture cache lock with a full fence on both sides (old behaviour) |
| `SOTC_PC_MEMORY_SERIAL=0` | game memory import not serialized with sparse binds (old behaviour) |

### Tools (`tools/linux/`)

- `ab_monitor.py`: in-run A/B. Follows the log (`SOTC_FPS=1`), records each 5 s window with the active state and the
  per-frame CPU (user, system, total) of the draw thread, the CP and the recorder from `/proc`, and writes the next
  state to `BB_TOGGLE_FILE`.
- `ab_analyze.py`: per-state effect by regression (commands per frame and run as covariates).
- `ab_paired.py`: across-run A/B paired by scene second (the opening demo is the same every run).
- `perf_analyze.py`: summarises a `perf` profile by category and function, in ms per frame.
- `hang_dump.py` / `resym.py`: every thread's stack in a hung game **without ptrace**. `SIGUSR2` via `tgkill`
  triggers `bb-probe`'s `thread_dump` handler, which walks the frame pointers and now also scans the stack for return
  addresses, because threads stopped inside libc (no frame pointers) cut the walk. The script then symbolises the
  addresses with `/proc/<pid>/maps` and `addr2line`.
