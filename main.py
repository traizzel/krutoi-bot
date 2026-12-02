import os
import discord
from discord.ext import commands
import asyncio
import time

# Токен 
TOKEN = os.getenv('DISCORD_TOKEN')

USER_SOUNDS = {
    858204607423840257: 'Andrey.wav',
    571367423320522752: 'Petya.wav',
    488612016571809802: 'vanya.wav',
    500241498693042176: 'kaban.wav',
    630745011486720030: 'krutoi.wav',
    451603584916914196: 'vadim.wav',
}

intents = discord.Intents.default()
intents.voice_states = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)

active_tracks = []
play_session_id = 0

async def start_mixed_playback(vc):
    global play_session_id, active_tracks
    play_session_id += 1
    current_session = play_session_id

    now = time.time()
    active_tracks = [(f, t) for f, t in active_tracks if now - t < 10.0]

    if not active_tracks:
        return

    if len(active_tracks) == 1:
        filename, start_time = active_tracks[0]
        offset = max(0.0, now - start_time)
        source = discord.FFmpegPCMAudio(
            filename,
            before_options=f'-ss {offset:.2f}',
            options='-vn -ar 48000 -ac 2'
        )
    else:
        filter_parts = [f'[{idx}:a]' for idx in range(len(active_tracks))]
        filter_complex = f'{"".join(filter_parts)}amix=inputs={len(active_tracks)}:duration=longest:dropout_transition=0:normalize=0'
        
        first_file, first_start = active_tracks[0]
        first_offset = max(0.0, now - first_start)
        
        other_inputs = []
        for filename, start_time in active_tracks[1:]:
            offset = max(0.0, now - start_time)
            other_inputs.append(f'-ss {offset:.2f} -i "{filename}"')

        source = discord.FFmpegPCMAudio(
            first_file,
            before_options=f'-ss {first_offset:.2f} {" ".join(other_inputs)}',
            options=f'-filter_complex "{filter_complex}" -vn -ar 48000 -ac 2'
        )

    if vc.is_playing():
        vc.stop()

    vc.play(source)

    while vc.is_playing():
        await asyncio.sleep(0.2)
        if play_session_id != current_session:
            return

    if play_session_id == current_session:
        active_tracks.clear()
        await asyncio.sleep(0.4)
        await vc.disconnect(force=True)

@bot.event
async def on_ready():
    print(f'Бот {bot.user} успешно запущен на хостинге!')

@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot or member.id not in USER_SOUNDS:
        return

    if before.channel != after.channel and after.channel is not None:
        voice_channel = after.channel
        sound_file = USER_SOUNDS[member.id]

        try:
            vc = member.guild.voice_client

            if vc is None or not vc.is_connected():
                vc = await voice_channel.connect(reconnect=False)
                await asyncio.sleep(1.0)
            elif vc.channel != voice_channel:
                await vc.move_to(voice_channel)

            active_tracks.append((sound_file, time.time()))
            asyncio.create_task(start_mixed_playback(vc))

        except Exception as e:
            print(f'Ошибка при микшировании: {e}')

if not TOKEN:
    print('ОШИБКА: Не найдена переменная окружения DISCORD_TOKEN!')
else:
    bot.run(TOKEN)
