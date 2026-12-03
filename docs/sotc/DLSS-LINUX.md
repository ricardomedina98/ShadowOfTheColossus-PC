# DLSS no Linux / DLSS on Linux

**Português** · [English](#english)

O DLSS (super resolução e DLAA) e a geração de quadros DLSS-G funcionam no Linux com placas NVIDIA RTX
através do [sl-ngx](https://github.com/Aurora-Viewer/sl-ngx), uma biblioteca MIT que implementa a
interface pública do NVIDIA Streamline sobre o NVIDIA NGX. No Windows o port usa o Streamline oficial
da NVIDIA, que só existe para Windows (#513). No Linux a DLSS-G é 2x e sem Reflex (abaixo); o FSR 3
continua como alternativa.

Nada da NVIDIA vem com o port nem está neste repositório: cada jogador baixa o SDK do DLSS da
NVIDIA, aceita a licença dele e compila o sl-ngx para uso próprio.

## Como instalar

Precisa de uma placa NVIDIA RTX (série 20 ou mais nova), do driver proprietário da NVIDIA (o pacote
traz `libnvidia-ngx.so`; testado com o 620.73.04), `g++`, `make`, `git` e os headers do Vulkan.

1. **SDK do DLSS da NVIDIA.** Leia a licença (<https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt>,
   "NVIDIA RTX SDKs License"). Baixar e usar o SDK significa aceitá-la. Só a parte do Linux (uns 240 MB):

   ```bash
   git clone --filter=blob:none --sparse --depth 1 --branch v310.9.16 \
       https://github.com/NVIDIA/DLSS.git ~/dlss-sdk
   cd ~/dlss-sdk
   git sparse-checkout set --no-cone /include/ /lib/Linux_x86_64/libnvsdk_ngx.a \
       /lib/Linux_x86_64/rel/ /LICENSE.txt
   ```

2. **sl-ngx**, compilado contra o SDK:

   ```bash
   git clone https://github.com/Aurora-Viewer/sl-ngx.git ~/sl-ngx
   cd ~/sl-ngx
   make DLSS_SDK=$HOME/dlss-sdk && make check DLSS_SDK=$HOME/dlss-sdk
   ```

   Opcional: o teste na placa (`PASS` esperado):
   `make tests/smoke-build DLSS_SDK=$HOME/dlss-sdk && tests/smoke $HOME/dlss-sdk/lib/Linux_x86_64/rel`.

3. **A pasta `ngx`.** Copie a biblioteca e os modelos da NVIDIA para `~/.local/share/sotc-pc/ngx/`
   (a pasta de dados da AppImage): `libnvidia-ngx-dlss.so.*` para o DLSS e
   `libnvidia-ngx-dlssg.so.*` para a DLSS-G (RTX 40 ou mais nova). O caminho deve ser só ASCII:

   ```bash
   mkdir -p ~/.local/share/sotc-pc/ngx
   cp ~/sl-ngx/libsl_ngx.so ~/dlss-sdk/lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.* \
       ~/dlss-sdk/lib/Linux_x86_64/rel/libnvidia-ngx-dlssg.so.* ~/.local/share/sotc-pc/ngx/
   ```

4. No lançador, **Ampliação → NVIDIA DLSS** e o modo (DLAA, Qualidade, Equilibrado, Desempenho,
   Ultra Desempenho). A opção só aparece no Linux quando a pasta tem `libsl_ngx.so` e
   `libnvidia-ngx-dlss.so.*`. No registro (`~/.local/share/sotc-pc/user/last_run.log`):

   ```
   SOTC DLSS: sl-ngx loaded from /home/<você>/.local/share/sotc-pc/ngx
   SOTC DLSS: super resolution available (0)
   ```

   No jogo, o medidor de desempenho (**F10**) mostra a ampliação de cada quadro, por exemplo
   `Ampliação: DLSS Quality 1664x936 -> 2560x1440` (em verde). Se o DLSS foi pedido mas não está
   disponível, mostra `FSR 1 …` e, em amarelo, `(DLSS indisponível, veja o registro)`. Com a opção
   **Comparar DLSS com FSR 1 (F9)** do lançador, **F9** alterna os dois durante o jogo.

5. **DLSS-G:** no lançador, **Geração de quadros → NVIDIA DLSS-G** (aparece no Linux quando a pasta
   tem `libnvidia-ngx-dlssg.so.*`). Vale com qualquer ampliação. No jogo, **F8** alterna desligada →
   DLSS-G → FSR 3, e o medidor F10 mostra `DLSS-G x2: ~N FPS na tela`. No registro:

   ```
   SOTC DLSSG: DLSS frame generation available (sl-ngx, 2x, presented by the port, no Reflex)
   SOTC DLSSG: first generated frame (sl-ngx), 2560x1440 from render 1664x936, HUD kept from the game frame
   ```

## Como funciona

- O binário do port (GPL) **não** é ligado ao NGX nem a nada da NVIDIA. O `bb-probe` abre
  `libsl_ngx.so` com `dlopen` só numa placa NVIDIA e quando o DLSS (`SOTC_UPSCALER=dlss`) ou a geração
  de quadros (`SOTC_FRAMEGEN` diferente de `off`) foi pedido, como faz com as DLLs do Streamline no
  Windows. O código da NVIDIA (o núcleo estático `libnvsdk_ngx.a` e os modelos
  `libnvidia-ngx-*.so.*`) fica nessa biblioteca separada, que o jogador compila com o SDK dele.
- Sem o interposer do Streamline, a integração é manual (`eUseManualHooking`): o Vulkan continua com o
  loader do sistema. Antes de `vkCreateDevice`, o port pergunta ao NGX
  (`slSetVulkanInfo` sem device e `slGetFeatureRequirements(kFeatureDLSS)`) quais extensões ele precisa
  e liga-as no device: `VK_NVX_binary_import`, `VK_NVX_image_view_handle`, `VK_KHR_push_descriptor` e
  `descriptorIndexing`. `VK_EXT_buffer_device_address` fica de fora, porque o `bufferDeviceAddress` do
  Vulkan 1.2 já está ligado e os dois juntos são inválidos. Depois de criar o device, `slSetVulkanInfo`
  inicia o NGX nele. O resto da super resolução (tags, constantes, `slEvaluateFeature`) é o mesmo
  código do Windows.
- **DLSS-G.** No Windows o Streamline engancha a swapchain e apresenta os quadros gerados. O sl-ngx não
  tem ganchos: a aplicação avalia `kFeatureDLSS_G` e apresenta o quadro. O port já fazia isso para o FSR 3
  (`vk_fsrfg.cpp`). A cada quadro do jogo, o presenter copia o quadro mostrado e o quadro sem HUD,
  apresenta o quadro gerado e, meio quadro depois, o do jogo. No modo DLSS-G, só a geração muda:
  `Dlssg::EvaluateFrameGen` chama o NGX com o quadro mostrado, o quadro sem HUD, a profundidade e os
  vetores de movimento do jogo e as constantes da câmera. O HUD do quadro do jogo volta por cima, como no
  FSR 3. As extensões que só o presentador do sl-ngx usaria (`VK_NV_low_latency2`, `present_id`, …) não
  são ligadas.
- Se a biblioteca não estiver lá, ou se o NGX recusar a placa, o jogo segue com o FSR 1 e o FSR 3, sem
  travar, e deixa uma linha no registro, por exemplo:
  `SOTC DLSS: .../ngx/libsl_ngx.so not loaded (...): no DLSS (FSR 1) nor DLSS-G (FSR 3)`. Sem
  `libnvidia-ngx-dlssg.so.*`, só a DLSS-G fica de fora (`DLSS frame generation not supported here`).
- A placa NVIDIA é detectada no Linux pelo fabricante PCI (`/sys/class/drm/card*/device/vendor`),
  antes do Vulkan.

## Variáveis

| Variável | Valor |
|---|---|
| `SOTC_UPSCALER=dlss` | liga o DLSS (o lançador ajusta) |
| `SOTC_FRAMEGEN=dlss` | começa com a DLSS-G (o lançador ajusta; `auto`: DLSS-G se a placa tiver, senão FSR 3) |
| `SOTC_NGX_DIR` | pasta com `libsl_ngx.so` e os modelos `libnvidia-ngx-*.so.*`. O lançador passa a primeira que encontrar: `SOTC_NGX_DIR`, `~/.local/share/sotc-pc/ngx`, `bin/ngx` ao lado do `bb-probe`. Sem o lançador, o padrão do `bb-probe` é `bin/ngx` |
| `SOTC_DLSSG_LOG=1` / `2` | mensagens do sl-ngx no registro (`2`: detalhadas) |

As outras opções do DLSS (`SOTC_DLSS_PRESET`, `SOTC_DLSS_SHARPEN`, `SOTC_DLSS_COMPARE`…) são as mesmas
do Windows (`docs/sotc/README-SotC.md`).

## Limitações

- DLSS-G só 2x (um quadro gerado por quadro do jogo): o sl-ngx não tem os modos 3x/4x/6x nem o
  dinâmico do Windows. Sem Reflex: a latência é a do FSR 3 FG. O presentador do sl-ngx teria Reflex,
  mas exigiria refazer a swapchain e as filas do port.
- O sl-ngx ignora o tag `BiasCurrentColorHint`, que no Windows faz o DLSS favorecer o quadro atual
  no céu. A diferença é pequena.
- O sl-ngx é um projeto novo e só foi testado neste jogo nesta máquina (abaixo).

## Testes

Máquina: CachyOS, Ryzen 7 5700G, RTX 4070 12 GB, driver 620.73.04, monitor 2560x1440. SDK do DLSS
310.9.16 e sl-ngx `9d4aa47`.

- **sl-ngx sozinho:** `make check` passa. Os testes `tests/smoke` de DLSS, Ray Reconstruction, segundo
  device e geração de quadros dão `PASS`.
- **No jogo** (DLSS Quality, saída 2560x1440): o registro mostra `sl-ngx loaded`,
  `super resolution available (0)` e `upscaling 1664x936 -> 2560x1440`. A imagem sai correta e o jogo
  fecha com código 0. A geração de quadros FSR 3 continua funcionando por cima do DLSS.
- **Sem a biblioteca** (`SOTC_NGX_DIR` numa pasta vazia): uma linha no registro, o jogo segue com FSR 1,
  sem travar, e fecha com código 0.
- **Desempenho**: demo de abertura sem controle, 240 s, medido a partir dos 60 s. Build de
  desenvolvimento (sem PGO nem LTO), FSR 3 FG ligado:

  | Ampliação | Render → saída | FPS médio | Mínimo |
  |---|---|---|---|
  | FSR 1 | 2560x1440 → 2560x1440 | 47.2 | 27 |
  | DLSS Quality | 1664x936 → 2560x1440 | 49.1 | 29 |
  | DLAA | 2560x1440 → 2560x1440 | 46.9 | 26 |

  O port é limitado pela CPU (`GpuCommandProcessor`): o DLSS ganha pouco em FPS e serve sobretudo à
  qualidade da imagem (antisserrilhado temporal estável). O DLAA custa quase o mesmo que o FSR 1 nativo.
  Com build PGO + LTO, na mesma hora: DLSS Quality 50.5 FPS, FSR 1 47.6. Os valores absolutos
  dependem da carga da máquina; compare só medições feitas juntas.
- **Medidor F10:** `Upscaler: DLSS Quality 1664x936 -> 2560x1440` em verde, conferido numa captura.
- **DLSS-G** (DLSS Quality, build de desenvolvimento, 240 s, mesma hora): o registro mostra
  `frame generation made, 2560x1440 (format 37), render 1664x936` e o primeiro quadro gerado com o HUD
  do quadro do jogo, sem erros do sl-ngx, e o jogo fecha com código 0.

  | Geração de quadros | FPS do jogo | Mínimo | Abaixo de 35 FPS | Na tela (2x) |
  |---|---|---|---|---|
  | FSR 3 | 49.3 | 28 | 9 % | ~99 |
  | DLSS-G | 51.3 | 32 | 2 % | ~103 |

  A DLSS-G não custa mais que o FSR 3. Trocar desligada → DLSS-G → FSR 3 a cada 8 s
  (`SOTC_FRAMEGEN_TEST_CYCLE=8`, 6 voltas) não deu erros.

---

## English

DLSS (super resolution and DLAA) and DLSS-G frame generation work on Linux with NVIDIA RTX cards
through [sl-ngx](https://github.com/Aurora-Viewer/sl-ngx), an MIT library that implements NVIDIA
Streamline's public interface on top of NVIDIA NGX. On Windows the port uses NVIDIA's own Streamline,
which exists for Windows only (#513). On Linux DLSS-G is 2x and without Reflex (below); FSR 3 stays
the alternative.

Nothing of NVIDIA's comes with the port or is in this repository: each player downloads NVIDIA's
DLSS SDK, accepts its licence and builds sl-ngx for their own use.

### Setup

You need an NVIDIA RTX card (20 series or newer), NVIDIA's proprietary driver (its package has
`libnvidia-ngx.so`; tested with 620.73.04), `g++`, `make`, `git` and the Vulkan headers.

1. **NVIDIA DLSS SDK.** Read its licence (<https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt>,
   "NVIDIA RTX SDKs License"); downloading and using the SDK means accepting it. The Linux part only
   (about 240 MB): the `git clone … --sparse` and `git sparse-checkout set …` commands above.
2. **sl-ngx**, built against the SDK: `make DLSS_SDK=$HOME/dlss-sdk && make check DLSS_SDK=$HOME/dlss-sdk`.
   Optional GPU check: `make tests/smoke-build …` then `tests/smoke <SDK>/lib/Linux_x86_64/rel` (prints `PASS`).
3. **The `ngx` folder.** Copy `libsl_ngx.so` and the SDK's `lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.*`
   (DLSS) and `libnvidia-ngx-dlssg.so.*` (DLSS-G, RTX 40 or newer) to `~/.local/share/sotc-pc/ngx/`
   (the AppImage's data folder). The path must be ASCII only.
4. In the launcher, **Upscaler → NVIDIA DLSS** and the mode. On Linux the choice appears only when
   that folder has `libsl_ngx.so` and `libnvidia-ngx-dlss.so.*`. The log then says
   `SOTC DLSS: sl-ngx loaded from …` and `SOTC DLSS: super resolution available (0)`. In game, the
   performance overlay (**F10**) shows each frame's upscaler, e.g. `Upscaler: DLSS Quality 1664x936 ->
   2560x1440` (green); when DLSS was asked for but is unavailable it shows `FSR 1 …` and, in yellow,
   `(DLSS unavailable, see the log)`. With the launcher's **Compare DLSS with FSR 1 (F9)**, **F9**
   switches between the two in game.
5. **DLSS-G:** in the launcher, **Frame generation → NVIDIA DLSS-G** (listed on Linux when the folder has
   `libnvidia-ngx-dlssg.so.*`), with any upscaler. In game **F8** switches off → DLSS-G → FSR 3, and the F10
   overlay shows `DLSS-G x2: ~N FPS shown`. The log says `DLSS frame generation available (sl-ngx, 2x,
   presented by the port, no Reflex)` and `first generated frame (sl-ngx), …`.

### How it works

- The port's (GPL) binary does **not** link NGX or anything of NVIDIA's. `bb-probe` opens
  `libsl_ngx.so` with `dlopen` only on an NVIDIA card and when DLSS (`SOTC_UPSCALER=dlss`) or frame
  generation (`SOTC_FRAMEGEN` other than `off`) is asked for, as it does with Streamline's DLLs on
  Windows. NVIDIA's code (the static NGX core `libnvsdk_ngx.a` and the `libnvidia-ngx-*.so.*` models)
  stays in that separate library, built by the player with their SDK.
- Without Streamline's interposer the integration is manual (`eUseManualHooking`) and Vulkan keeps
  the system loader. Before `vkCreateDevice` the port asks NGX (`slSetVulkanInfo` without a device,
  then `slGetFeatureRequirements(kFeatureDLSS)`) for the extensions it needs and enables them on the
  device: `VK_NVX_binary_import`, `VK_NVX_image_view_handle`, `VK_KHR_push_descriptor` and
  `descriptorIndexing`. `VK_EXT_buffer_device_address` is left out, because Vulkan 1.2's
  `bufferDeviceAddress` is already on and the two together are invalid. After the device is made,
  `slSetVulkanInfo` starts NGX on it. The rest of super resolution (tags, constants, `slEvaluateFeature`)
  is the Windows code.
- **DLSS-G.** On Windows Streamline hooks the swapchain and presents the generated frames. sl-ngx has no
  hooks: the application evaluates `kFeatureDLSS_G` and presents the frame, which the port already did
  for FSR 3 (`vk_fsrfg.cpp`). At each game frame the presenter copies the shown frame and the HUD-less
  frame, presents the generated frame and, half a frame later, the game's. In the DLSS-G mode only the
  generation changes: `Dlssg::EvaluateFrameGen` calls NGX with the shown frame, the HUD-less frame, the
  game's depth and motion vectors and the camera constants. The game frame's HUD is put back over it, as
  with FSR 3. The extensions only sl-ngx's presenter would use (`VK_NV_low_latency2`, `present_id`, …)
  are not enabled.
- Without the library, or when NGX refuses the card, the game goes on with FSR 1 and FSR 3, without a
  crash, and logs one line (`SOTC DLSS: …/libsl_ngx.so not loaded (…): no DLSS (FSR 1) nor DLSS-G
  (FSR 3)`). Without `libnvidia-ngx-dlssg.so.*` only DLSS-G is left out (`DLSS frame generation not
  supported here`).
- On Linux the NVIDIA card is found from the PCI vendor (`/sys/class/drm/card*/device/vendor`),
  before Vulkan.

### Variables

| Variable | Value |
|---|---|
| `SOTC_UPSCALER=dlss` | turns DLSS on (set by the launcher) |
| `SOTC_FRAMEGEN=dlss` | starts with DLSS-G (set by the launcher; `auto`: DLSS-G when the card has it, else FSR 3) |
| `SOTC_NGX_DIR` | folder holding `libsl_ngx.so` and the `libnvidia-ngx-*.so.*` models. The launcher passes the first one it finds: `SOTC_NGX_DIR`, `~/.local/share/sotc-pc/ngx`, `bin/ngx` next to `bb-probe`. Without the launcher, `bb-probe` defaults to `bin/ngx` |
| `SOTC_DLSSG_LOG=1` / `2` | sl-ngx's messages in the log (`2`: verbose) |

The other DLSS options (`SOTC_DLSS_PRESET`, `SOTC_DLSS_SHARPEN`, `SOTC_DLSS_COMPARE`…) are the
Windows ones (`docs/sotc/README-SotC.md`).

### Limitations

- DLSS-G is 2x only (one generated frame per game frame): sl-ngx has no 3x/4x/6x or dynamic modes.
  No Reflex: the latency is FSR 3 FG's. sl-ngx's own presenter has Reflex but would need the port's
  swapchain and queues reworked.
- sl-ngx ignores the `BiasCurrentColorHint` tag, which on Windows makes DLSS favour the current frame
  in the sky. The difference is small.
- sl-ngx is a new project, tested only with this game on this machine (below).

### Tests

Machine: CachyOS, Ryzen 7 5700G, RTX 4070 12 GB, driver 620.73.04, 2560x1440 monitor. DLSS SDK
310.9.16, sl-ngx `9d4aa47`.

- **sl-ngx alone:** `make check` passes; `tests/smoke` for DLSS, Ray Reconstruction, a second device and
  frame generation print `PASS`.
- **In game** (DLSS Quality, 2560x1440 output): the log shows `sl-ngx loaded`,
  `super resolution available (0)` and `upscaling 1664x936 -> 2560x1440`. The picture is correct and the
  game exits with code 0. FSR 3 frame generation keeps working on top of DLSS.
- **Without the library** (`SOTC_NGX_DIR` on an empty folder): one log line, the game goes on with FSR 1,
  no crash, exit code 0.
- **Performance**: the opening attract demo with no input, 240 s, measured from 60 s. Development build
  (no PGO or LTO), FSR 3 frame generation on:

  | Upscaler | Render → output | Average FPS | Minimum |
  |---|---|---|---|
  | FSR 1 | 2560x1440 → 2560x1440 | 47.2 | 27 |
  | DLSS Quality | 1664x936 → 2560x1440 | 49.1 | 29 |
  | DLAA | 2560x1440 → 2560x1440 | 46.9 | 26 |

  The port is CPU-bound (`GpuCommandProcessor`): DLSS gains little in FPS and is mostly for image
  quality (stable temporal anti-aliasing). DLAA costs about the same as native FSR 1. With a PGO + LTO
  build, at the same time: DLSS Quality 50.5 FPS, FSR 1 47.6. The absolute values depend on the
  machine's load; compare only runs made together.
- **F10 overlay:** `Upscaler: DLSS Quality 1664x936 -> 2560x1440` in green, checked on a screenshot.
- **DLSS-G** (DLSS Quality, development build, 240 s, same time): the log shows `frame generation made,
  2560x1440 (format 37), render 1664x936` and the first generated frame with the game frame's HUD, no
  sl-ngx errors, exit code 0.

  | Frame generation | Game FPS | Minimum | Below 35 FPS | Shown (2x) |
  |---|---|---|---|---|
  | FSR 3 | 49.3 | 28 | 9 % | ~99 |
  | DLSS-G | 51.3 | 32 | 2 % | ~103 |

  DLSS-G costs no more than FSR 3. Switching off → DLSS-G → FSR 3 every 8 s
  (`SOTC_FRAMEGEN_TEST_CYCLE=8`, 6 rounds) gave no errors.
