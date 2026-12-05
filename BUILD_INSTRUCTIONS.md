# SV Visuals (Minecraft 1.21.4 — Fabric)

## Как собрать готовый `.jar` мод на Windows:
1. Установите **JDK 21** (например, Eclipse Temurin 21) и **Gradle** (либо откройте папку `SV-Visuals-1.21.4` в **IntelliJ IDEA**, она сама скачает Gradle Wrapper).
2. В терминале внутри папки проекта выполните:
   ```bash
   gradle build
   ```
3. Готовый файл мода появится в папке:
   `build/libs/sv-visuals-1.21.4-1.0.0.jar`
4. Скопируйте `.jar` в папку `.minecraft/mods` вместе с **Fabric API 1.21.4** и нажмите **Right Shift** в игре!
