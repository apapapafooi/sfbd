#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EconGrowth v1.1 — генератор мода экономики для Minecraft 1.21.1 Fabric (одиночная игра).
Запуск: python make_econgrowth.py [--no-build] [папка]"""
import os, sys, json, struct, zlib, random, shutil, subprocess, urllib.request, pathlib

ARGS = [a for a in sys.argv[1:] if not a.startswith('-')]
ROOT = pathlib.Path(ARGS[0] if ARGS else 'econgrowth').resolve()
NO_BUILD = '--no-build' in sys.argv

def w(rel, text):
    p = ROOT / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8')

def png(rel, canvas):
    h, wd = len(canvas), len(canvas[0])
    raw = b''.join(b'\x00' + bytes(v for px in row for v in px) for row in canvas)
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    out = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', wd, h, 8, 6, 0, 0, 0))
    out += chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    p = ROOT / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(out)

def art(rows, pal, size=16):
    c = [[(0,0,0,0)]*size for _ in range(size)]
    for y in range(size):
        row = rows[y] if y < len(rows) else ''
        for x in range(size):
            ch = row[x] if x < len(row) else '.'
            if ch in pal: c[y][x] = pal[ch]
    return c

def canvas(size, col): return [[col]*size for _ in range(size)]

def stable_seed(text):
    """Stable FNV-1a seed: unlike hash(), identical inputs render identical assets."""
    value = 2166136261
    for byte in text.encode('utf-8'):
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return value
def rect(c,x,y,ww,hh,col):
    for j in range(y,y+hh):
        for i in range(x,x+ww):
            if 0<=j<len(c) and 0<=i<len(c[0]): c[j][i]=col
def grain(c,seed,amp=10,box=None):
    r=random.Random(seed); x0,y0,x1,y1 = box or (0,0,len(c[0]),len(c))
    for y in range(y0,y1):
        for x in range(x0,x1):
            p=c[y][x]
            if p[3]==0: continue
            d=r.randint(-amp,amp)
            c[y][x]=(max(0,min(255,p[0]+d)),max(0,min(255,p[1]+d)),max(0,min(255,p[2]+d)),p[3])

def textures():
    A='src/main/resources/assets/econgrowth/textures/'
    T=lambda a:(a[0],a[1],a[2],255)
    png(A+'item/coin.png', art([
        "................",".....oooooo.....","...ooyyyyyyoo...","..oyyllllllyyo..",
        "..oyyllyyllyyo..",".oyylllyylllyyo.",".oyyllyyyyllyyo.",".oyyllyyyyllyyo.",
        ".oyyllyyyyllyyo.",".oyylllyylllyyo.","..oyyllyyllyyo..","..oyyllllllyyo..",
        "...ooyyyyyyoo...",".....oooooo.....","................","................"],
        {'o':T((122,78,12)),'y':T((226,178,52)),'l':T((255,226,140))}))
    png(A+'item/banknote.png', art([
        "................","................","..gggggggggggg..","..gllllllllllg..",
        "..glGGGGGGGGlg..","..glGddddddGlg..","..glGdLLLLdGlg..","..glGdLddLdGlg..",
        "..glGdLLLLdGlg..","..glGddddddGlg..","..glGGGGGGGGlg..","..gllllllllllg..",
        "..gggggggggggg..","................","................","................"],
        {'g':T((28,74,44)),'l':T((150,205,160)),'G':T((72,140,88)),'d':T((30,86,52)),'L':T((214,240,214))}))
    png(A+'item/cheque.png', art([
        "................","...pppppppppp...","...pPPPPPPPPp...","...pPddddddPp...",
        "...pPPPPPPPPp...","...pPdddPPPPp...","...pPPPPPPPPp...","...pPdddddPPp...",
        "...pPPPPPPPPp...","...pPPrrPPPPp...","...pPPrrPPPPp...","...pPPPPPPPPp...",
        "...pppppppppp...","................","................","................"],
        {'p':T((120,116,108)),'P':T((238,234,222)),'d':T((70,70,80)),'r':T((176,44,44))}))
    png(A+'item/bank_card.png', art([
        "................","................","..bbbbbbbbbbbb..","..bBBBBBBBBBBb..",
        "..bBccBBBBBBBb..","..bBccBBBBBBBb..","..bBBBBBBBBBBb..","..bBddddddddBb..",
        "..bBBBBBBBBBBb..","..bBBBddddBBBb..","..bBBBBBBBBBBb..","..bbbbbbbbbbbb..",
        "................","................","................","................"],
        {'b':T((18,34,74)),'B':T((46,84,168)),'c':T((226,190,70)),'d':T((22,30,54))}))
    png(A+'item/license.png', art([
        "................","....pppppppp....","...pPPPPPPPPp...","...pPddddddPp...",
        "...pPPPPPPPPp...","...pPdddddPPp...","...pPPPPPPPPp...","...pPddddddPp...",
        "...pPPPPPPPPp...","...pPPggPPPPp...","...pPPggPPPPp...","...pPPPPPPPPp...",
        "....pppppppp....","................","................","................"],
        {'p':T((128,106,66)),'P':T((244,236,210)),'d':T((84,74,60)),'g':T((196,152,40))}))

    def block(name, side, top, deco):
        c=canvas(16,side); grain(c,stable_seed(name)&999,8); deco(c,'side'); png(A+'block/%s_side.png'%name,c)
        c=canvas(16,top); grain(c,(stable_seed(name)>>3)&999,6); deco(c,'top'); png(A+'block/%s_top.png'%name,c)
    def d_register(c,k):
        if k=='side':
            rect(c,2,3,12,6,(40,44,52,255)); rect(c,3,4,10,4,(86,170,120,255))
            for i in range(3): rect(c,3+i*4,11,3,2,(214,178,60,255))
        else:
            rect(c,2,2,12,12,(58,62,70,255))
            for y in range(3):
                for x in range(3): rect(c,4+x*3,4+y*3,2,2,(196,198,204,255))
    def d_atm(c,k):
        if k=='side':
            rect(c,2,2,12,7,(24,30,40,255)); rect(c,3,3,10,5,(70,150,200,255))
            rect(c,4,10,8,2,(40,46,56,255)); rect(c,5,13,6,1,(214,178,60,255))
        else:
            rect(c,3,3,10,10,(140,146,156,255)); rect(c,6,6,4,4,(60,66,76,255))
    def d_terminal(c,k):
        if k=='side':
            rect(c,2,2,12,8,(30,36,30,255)); rect(c,3,3,10,6,(60,190,110,255)); rect(c,4,11,8,3,(96,74,44,255))
        else:
            rect(c,2,2,12,12,(26,120,74,255)); rect(c,5,5,6,6,(120,240,170,255))
    def d_counter(c,k):
        if k=='side':
            for y in (3,7,11): rect(c,0,y,16,1,(104,76,44,255))
        else:
            for r in range(7,0,-2): rect(c,8-r,8-r,r*2,r*2,(168,132,82,255) if r%4 else (140,106,62,255))
    block('cash_register',(150,114,70,255),(168,170,176,255),d_register)
    block('atm',(156,160,168,255),(176,180,188,255),d_atm)
    block('market_terminal',(146,110,66,255),(40,150,92,255),d_terminal)
    block('counter',(162,126,78,255),(180,144,92,255),d_counter)

    s=canvas(64,(0,0,0,0))
    skin,shirt,apron,pants,hair,shoe=(224,172,105,255),(58,108,122,255),(128,86,48,255),(52,56,68,255),(60,42,28,255),(36,36,42,255)
    rect(s,0,0,32,16,skin); rect(s,16,16,24,16,shirt); rect(s,40,16,16,16,shirt); rect(s,0,16,16,16,pants)
    rect(s,8,0,8,8,hair); rect(s,8,8,8,2,hair)
    rect(s,0,8,8,3,hair); rect(s,16,8,8,3,hair); rect(s,24,8,8,3,hair)
    rect(s,10,12,2,1,(250,250,250,255)); rect(s,13,12,2,1,(250,250,250,255))
    rect(s,11,12,1,1,(40,60,90,255)); rect(s,13,12,1,1,(40,60,90,255)); rect(s,11,14,3,1,(150,100,80,255))
    rect(s,20,24,8,8,apron); rect(s,44,28,4,4,skin); rect(s,4,29,12,3,shoe)
    grain(s,7,6,(0,0,64,32)); png(A+'entity/merchant.png',s)

    # GUI: тёмная фактурная панель с тонкой золотой рамкой (9-slice, 64x64).
    g = canvas(64,(28,55,43,255))
    grain(g,812,9,(7,7,57,57))
    rect(g,0,0,64,3,(83,48,31,255)); rect(g,0,61,64,3,(83,48,31,255))
    rect(g,0,0,3,64,(83,48,31,255)); rect(g,61,0,3,64,(83,48,31,255))
    rect(g,3,3,58,2,(218,166,75,255)); rect(g,3,59,58,2,(218,166,75,255))
    rect(g,3,3,2,58,(218,166,75,255)); rect(g,59,3,2,58,(218,166,75,255))
    rect(g,7,7,50,1,(121,153,100,255)); rect(g,7,56,50,1,(121,153,100,255))
    for x,y in ((5,5),(58,5),(5,58),(58,58)): rect(g,x,y,2,2,(250,211,130,255))
    png(A+'gui/panel.png',g)

def resources():
    R = 'src/main/resources/'
    items={'coin':'Монета (1 ₭)','banknote':'Банкнота (100 ₭)','cheque':'Чек (1000 ₭)',
           'bank_card':'Банковская карта','license':'Лицензия на бизнес'}
    blocks={'cash_register':'Касса','atm':'Банкомат','market_terminal':'Рыночный терминал','counter':'Прилавок'}
    for k in items:
        w(R+'assets/econgrowth/models/item/%s.json'%k,
          '{"parent":"minecraft:item/generated","textures":{"layer0":"econgrowth:item/%s"}}'%k)
    for k in blocks:
        w(R+'assets/econgrowth/blockstates/%s.json'%k,'{"variants":{"":{"model":"econgrowth:block/%s"}}}'%k)
        w(R+'assets/econgrowth/models/block/%s.json'%k,
          '{"parent":"minecraft:block/cube_bottom_top","textures":{"top":"econgrowth:block/%s_top",'
          '"side":"econgrowth:block/%s_side","bottom":"minecraft:block/oak_planks"}}'%(k,k))
        w(R+'assets/econgrowth/models/item/%s.json'%k,'{"parent":"econgrowth:block/%s"}'%k)
    ru={}
    for k,v in items.items(): ru['item.econgrowth.'+k]=v
    for k,v in blocks.items(): ru['block.econgrowth.'+k]=v
    ru.update({'entity.econgrowth.merchant':'Торговец','key.econgrowth.open':'Открыть экономику','category.econgrowth':'EconGrowth'})
    w(R+'assets/econgrowth/lang/ru_ru.json',json.dumps(ru,ensure_ascii=False,indent=2))
    en=dict(ru); en.update({'item.econgrowth.coin':'Coin (1)','item.econgrowth.banknote':'Banknote (100)',
        'item.econgrowth.cheque':'Cheque (1000)','item.econgrowth.bank_card':'Bank Card','item.econgrowth.license':'Business License',
        'block.econgrowth.cash_register':'Cash Register','block.econgrowth.atm':'ATM','block.econgrowth.market_terminal':'Market Terminal',
        'block.econgrowth.counter':'Counter','entity.econgrowth.merchant':'Merchant','key.econgrowth.open':'Open Economy'})
    w(R+'assets/econgrowth/lang/en_us.json',json.dumps(en,ensure_ascii=False,indent=2))
    w(R+'data/econgrowth/recipe/bank_card.json',
      '{"type":"minecraft:crafting_shaped","pattern":["GGG","PRP","GGG"],'
      '"key":{"G":{"item":"minecraft:gold_nugget"},"P":{"item":"minecraft:paper"},"R":{"item":"minecraft:redstone"}},'
      '"result":{"id":"econgrowth:bank_card","count":1}}')
    w(R+'data/econgrowth/recipe/license.json',
      '{"type":"minecraft:crafting_shaped","pattern":["PPP","PGP","PEP"],'
      '"key":{"P":{"item":"minecraft:paper"},"G":{"item":"minecraft:gold_ingot"},"E":{"item":"minecraft:emerald"}},'
      '"result":{"id":"econgrowth:license","count":1}}')
    w(R+'pack.mcmeta','{"pack":{"description":"EconGrowth","pack_format":34,"supported_formats":[34,99]}}')
    w(R+'fabric.mod.json','''{
  "schemaVersion": 1, "id": "econgrowth", "version": "1.1.0",
  "name": "EconGrowth", "description": "Валюта, рынок, профессии, бизнесы, инвестиции и NPC для одиночной игры.",
  "license": "MIT",
  "entrypoints": { "main": ["com.econgrowth.EconMod"], "client": ["com.econgrowth.EconMod$Client"] },
  "depends": { "fabricloader": ">=0.16.0", "minecraft": "~1.21.1", "java": ">=21", "fabric-api": "*" }
}''')

def build_files():
    w('gradle.properties','''org.gradle.jvmargs=-Xmx2G
org.gradle.parallel=false
org.gradle.caching=true
org.gradle.configureondemand=true
minecraft_version=1.21.1
yarn_mappings=1.21.1+build.3
loader_version=0.16.9
loom_version=1.7-SNAPSHOT
fabric_version=0.102.0+1.21.1
mod_version=1.1.0
maven_group=com.econgrowth
archives_base_name=econgrowth
''')
    w('settings.gradle','''pluginManagement {
    repositories {
        maven { name = 'Fabric'; url = 'https://maven.fabricmc.net/' }
        mavenCentral(); gradlePluginPortal()
    }
}
rootProject.name = 'econgrowth'
''')
    w('build.gradle','''plugins { id 'fabric-loom' version "${loom_version}" }
version = project.mod_version
group = project.maven_group
base { archivesName = project.archives_base_name }
repositories { mavenCentral() }
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    minecraft "com.mojang:minecraft:${minecraft_version}"
    mappings "net.fabricmc:yarn:${yarn_mappings}:v2"
    modImplementation "net.fabricmc:fabric-loader:${loader_version}"
    modImplementation "net.fabricmc.fabric-api:fabric-api:${fabric_version}"
}
tasks.withType(JavaCompile).configureEach { options.release = 21; options.encoding = 'UTF-8' }
tasks.test { useJUnitPlatform() }
java { sourceCompatibility = JavaVersion.VERSION_21; targetCompatibility = JavaVersion.VERSION_21 }
''')

def build():
    java='java'
    if os.environ.get('JAVA_HOME'):
        cand=pathlib.Path(os.environ['JAVA_HOME'])/'bin'/('java.exe' if os.name=='nt' else 'java')
        if cand.exists(): java=str(cand)
    # Всегда используем закреплённый Gradle Wrapper 8.10: системный Gradle
    # на CI может быть новее и несовместим с Fabric Loom 1.7.
    jar=ROOT/'gradle'/'wrapper'/'gradle-wrapper.jar'
    if not jar.exists():
        jar.parent.mkdir(parents=True,exist_ok=True)
        for u in ['https://raw.githubusercontent.com/gradle/gradle/v8.10.0/gradle/wrapper/gradle-wrapper.jar',
                  'https://raw.githubusercontent.com/FabricMC/fabric-example-mod/master/gradle/wrapper/gradle-wrapper.jar']:
            try:
                print('скачиваю gradle wrapper…'); urllib.request.urlretrieve(u,jar); break
            except Exception as e: print('  не вышло:',e)
        if not jar.exists(): raise SystemExit('Не удалось получить Gradle Wrapper.')
    w('gradle/wrapper/gradle-wrapper.properties',
      'distributionBase=GRADLE_USER_HOME\ndistributionPath=wrapper/dists\n'
      + r'distributionUrl=https\://services.gradle.org/distributions/gradle-8.10-bin.zip'
      + '\nnetworkTimeout=10000\nvalidateDistributionUrl=true\nzipStoreBase=GRADLE_USER_HOME\nzipStorePath=wrapper/dists\n')
    cmd=[java,'-cp',str(jar),'org.gradle.wrapper.GradleWrapperMain','test','build','--no-daemon']
    print('сборка:',' '.join(cmd))
    r=subprocess.run(cmd,cwd=str(ROOT))
    jar=ROOT/'build'/'libs'/'econgrowth-1.1.0.jar'
    if r.returncode==0 and jar.exists():
        print('\nГОТОВО →',jar,'\nВ .minecraft/mods вместе с Fabric API. Клавиша G.')
    else:
        raise SystemExit(r.returncode or 1)

JAVA = r'''package com.econgrowth;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.mojang.brigadier.arguments.LongArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.EntityRendererRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.HudRenderCallback;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.event.player.PlayerBlockBreakEvents;
import net.fabricmc.fabric.api.event.player.UseBlockCallback;
import net.fabricmc.fabric.api.itemgroup.v1.ItemGroupEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.object.builder.v1.entity.FabricDefaultAttributeRegistry;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.block.AbstractBlock;
import net.minecraft.block.Block;
import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.block.CropBlock;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.client.gui.widget.ButtonWidget;
import net.minecraft.client.gui.widget.TextFieldWidget;
import net.minecraft.client.option.KeyBinding;
import net.minecraft.client.render.entity.EntityRendererFactory;
import net.minecraft.client.render.entity.MobEntityRenderer;
import net.minecraft.client.render.entity.model.EntityModelLayers;
import net.minecraft.client.render.entity.model.PlayerEntityModel;
import net.minecraft.client.util.InputUtil;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityType;
import net.minecraft.entity.LivingEntity;
import net.minecraft.entity.SpawnGroup;
import net.minecraft.entity.ai.goal.LookAroundGoal;
import net.minecraft.entity.ai.goal.LookAtEntityGoal;
import net.minecraft.entity.ai.goal.SwimGoal;
import net.minecraft.entity.ai.goal.WanderAroundFarGoal;
import net.minecraft.entity.attribute.DefaultAttributeContainer;
import net.minecraft.entity.attribute.EntityAttributes;
import net.minecraft.entity.damage.DamageSource;
import net.minecraft.entity.mob.MobEntity;
import net.minecraft.entity.mob.PathAwareEntity;
import net.minecraft.entity.mob.Monster;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.entity.player.PlayerInventory;
import net.minecraft.item.BlockItem;
import net.minecraft.item.Item;
import net.minecraft.item.ItemGroups;
import net.minecraft.item.ItemStack;
import net.minecraft.nbt.NbtCompound;
import net.minecraft.network.RegistryByteBuf;
import net.minecraft.network.codec.PacketCodec;
import net.minecraft.network.packet.CustomPayload;
import net.minecraft.registry.Registries;
import net.minecraft.registry.Registry;
import net.minecraft.registry.RegistryKey;
import net.minecraft.registry.RegistryKeys;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.command.CommandManager;
import net.minecraft.server.network.ServerPlayerEntity;
import net.minecraft.server.world.ServerWorld;
import net.minecraft.text.Text;
import net.minecraft.util.ActionResult;
import net.minecraft.util.Hand;
import net.minecraft.util.Formatting;
import net.minecraft.util.Identifier;
import net.minecraft.util.Rarity;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.math.BlockPos;
import net.minecraft.world.Heightmap;
import net.minecraft.world.World;
import org.lwjgl.glfw.GLFW;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;

/** EconGrowth 1.1 — экономика для одиночного мира. Один файл, ноль миксинов, ноль сетевых пакетов. */
public class EconMod implements ModInitializer {
    public static final String ID = "econgrowth";
    public static final Logger LOG = LoggerFactory.getLogger(ID);
    public static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    public static Cfg cfg = new Cfg();
    public static volatile String openRequest = null;
    public static Identifier id(String p) { return Identifier.of(ID, p); }

    public record ActionPayload(String action, String arg, long amount) implements CustomPayload {
        public static final Id<ActionPayload> ID = new Id<>(Identifier.of(EconMod.ID, "action"));
        public static final PacketCodec<RegistryByteBuf, ActionPayload> CODEC = PacketCodec.of(
                (value, buf) -> { buf.writeString(value.action(), 64); buf.writeString(value.arg(), 256); buf.writeLong(value.amount()); },
                buf -> new ActionPayload(buf.readString(64), buf.readString(256), buf.readLong()));
        @Override public Id<? extends CustomPayload> getId() { return ID; }
    }
    public record SnapshotPayload(String json) implements CustomPayload {
        public static final Id<SnapshotPayload> ID = new Id<>(Identifier.of(EconMod.ID, "snapshot"));
        public static final PacketCodec<RegistryByteBuf, SnapshotPayload> CODEC = PacketCodec.of(
                (value, buf) -> buf.writeString(value.json(), 32767),
                buf -> new SnapshotPayload(buf.readString(32767)));
        @Override public Id<? extends CustomPayload> getId() { return ID; }
    }
    public record OpenGuiPayload(String tab) implements CustomPayload {
        public static final Id<OpenGuiPayload> ID = new Id<>(Identifier.of(EconMod.ID, "open_gui"));
        public static final PacketCodec<RegistryByteBuf, OpenGuiPayload> CODEC = PacketCodec.of(
                (value, buf) -> buf.writeString(value.tab(), 32),
                buf -> new OpenGuiPayload(buf.readString(32)));
        @Override public Id<? extends CustomPayload> getId() { return ID; }
    }

    @Override public void onInitialize() {
        PayloadTypeRegistry.playC2S().register(ActionPayload.ID, ActionPayload.CODEC);
        PayloadTypeRegistry.playS2C().register(SnapshotPayload.ID, SnapshotPayload.CODEC);
        PayloadTypeRegistry.playS2C().register(OpenGuiPayload.ID, OpenGuiPayload.CODEC);
        ServerPlayNetworking.registerGlobalReceiver(ActionPayload.ID, (payload, context) -> {
            if ("refresh".equals(payload.action())) { Econ.wantFull = true; Econ.dirty = true; }
            else Econ.handle(context.player(), payload.action(), payload.arg(), payload.amount());
        });
        Cfg.load();
        Content.init();
        Cmd.init();
        ServerLifecycleEvents.SERVER_STARTED.register(Econ::start);
        ServerLifecycleEvents.SERVER_STOPPING.register(Econ::stop);
        ServerTickEvents.END_SERVER_TICK.register(Econ::tick);
        ServerPlayConnectionEvents.JOIN.register((h, s, srv) -> Econ.join(h.getPlayer()));
        ServerLivingEntityEvents.AFTER_DEATH.register(Econ::kill);
        PlayerBlockBreakEvents.AFTER.register((world, pl, pos, st, be) -> { if (!world.isClient) Econ.breakBlock(pl, st); });
        UseBlockCallback.EVENT.register(Econ::useBlock);
    }

    // ======================= КОНФИГ =======================
    public static class Cfg {
        public long startWallet = 500, killBounty = 15, oreBounty = 5, logBounty = 2, cropBounty = 3, dailyBase = 100;
        public double salesTax = 0.05, bankInterest = 0.01, elasticity = 400, buyMarkup = 1.18,
                moneyBaseline = 200000, fundFee = 0.02, hotMultiplier = 2.5;
        public int maxBusinesses = 8;
        public boolean hud = true, jobChat = true;
        public Map<String, Double> prices = new LinkedHashMap<>();
        public Map<String, Biz> business = new LinkedHashMap<>();
        public List<String> ores = Arrays.asList("minecraft:coal_ore","minecraft:iron_ore","minecraft:copper_ore",
                "minecraft:gold_ore","minecraft:redstone_ore","minecraft:lapis_ore","minecraft:diamond_ore",
                "minecraft:emerald_ore","minecraft:deepslate_coal_ore","minecraft:deepslate_iron_ore",
                "minecraft:deepslate_copper_ore","minecraft:deepslate_gold_ore","minecraft:deepslate_redstone_ore",
                "minecraft:deepslate_lapis_ore","minecraft:deepslate_diamond_ore","minecraft:deepslate_emerald_ore",
                "minecraft:nether_gold_ore","minecraft:nether_quartz_ore","minecraft:ancient_debris");
        public List<String> food = Arrays.asList("minecraft:wheat","minecraft:bread","minecraft:carrot","minecraft:potato",
                "minecraft:beetroot","minecraft:cod","minecraft:salmon","minecraft:cooked_beef","minecraft:cooked_porkchop",
                "minecraft:cooked_chicken","minecraft:egg","minecraft:pumpkin","minecraft:melon_slice","minecraft:sweet_berries",
                "minecraft:honey_bottle","minecraft:kelp","minecraft:apple");

        public static class Biz {
            public String name, accent; public long cost, income, upkeep;
            public Biz(String n, long c, long i, long u, String a) { name=n; cost=c; income=i; upkeep=u; accent=a; }
        }
        public Cfg() {
            String[][] p = {{"wheat","4"},{"carrot","3"},{"potato","3"},{"beetroot","3"},{"bread","12"},{"cooked_beef","14"},
                {"beef","8"},{"cooked_porkchop","14"},{"cooked_chicken","12"},{"mutton","8"},{"cod","12"},{"salmon","14"},
                {"egg","3"},{"sugar_cane","4"},{"pumpkin","8"},{"melon_slice","2"},{"sweet_berries","4"},{"kelp","2"},
                {"bamboo","2"},{"cactus","3"},{"apple","6"},{"honey_bottle","25"},{"honeycomb","18"},{"oak_log","6"},
                {"cobblestone","1"},{"obsidian","28"},{"clay_ball","4"},{"coal","12"},{"copper_ingot","10"},{"iron_ingot","45"},
                {"gold_ingot","90"},{"redstone","8"},{"lapis_lazuli","12"},{"quartz","14"},{"glowstone_dust","16"},
                {"amethyst_shard","22"},{"diamond","900"},{"emerald","400"},{"ender_pearl","700"},{"blaze_rod","320"},
                {"ghast_tear","450"},{"phantom_membrane","180"},{"slime_ball","30"},{"magma_cream","40"},{"spider_eye","6"},
                {"string","5"},{"rotten_flesh","2"},{"bone","5"},{"gunpowder","20"},{"leather","10"},{"rabbit_hide","8"},
                {"feather","4"},{"ink_sac","6"},{"glow_ink_sac","24"},{"prismarine_shard","26"},{"nether_wart","10"},
                {"netherite_ingot","6000"}};
            for (String[] e : p) prices.put("minecraft:" + e[0], Double.parseDouble(e[1]));
            business.put("stall",  new Biz("Лавка",         2500,   180,   40, "minecraft:red_terracotta"));
            business.put("farm",   new Biz("Ферма",         4000,   260,   60, "minecraft:hay_block"));
            business.put("bakery", new Biz("Пекарня",       6000,   380,   90, "minecraft:orange_terracotta"));
            business.put("smithy", new Biz("Кузница",      12000,   700,  180, "minecraft:polished_deepslate"));
            business.put("mine",   new Biz("Шахта",        20000,  1100,  300, "minecraft:stone_bricks"));
            business.put("tavern", new Biz("Таверна",      32000,  1700,  450, "minecraft:spruce_planks"));
            business.put("bank",   new Biz("Филиал банка", 60000,  2800,  700, "minecraft:quartz_block"));
            business.put("port",   new Biz("Порт",        120000,  5200, 1400, "minecraft:prismarine_bricks"));
        }
        public String deliverPick(Random r) {
            List<String> pool = new ArrayList<>();
            for (String k : prices.keySet()) if (food.contains(k) || k.endsWith("_ingot") || k.endsWith("_log") || k.equals("minecraft:string") || k.equals("minecraft:leather")) pool.add(k);
            return pool.isEmpty() ? "minecraft:wheat" : pool.get(r.nextInt(pool.size()));
        }
        public static void load() {
            try {
                Path p = FabricLoader.getInstance().getConfigDir().resolve("econgrowth.json");
                if (Files.exists(p)) { Cfg c = GSON.fromJson(Files.readString(p), Cfg.class); if (c != null) { cfg = c; return; } }
                Files.createDirectories(p.getParent()); Files.writeString(p, GSON.toJson(cfg));
            } catch (Exception e) { LOG.error("config", e); }
        }
    }

    // ======================= ДАННЫЕ =======================
    public static class Save {
        public long day = 0, seq = 0, worldXp = 0;
        public int worldLevel = 1;
        public double inflation = 1.0, fundNav = 100.0;
        public String event = "NONE"; public long eventEnd = -1;
        public List<String> hot = new ArrayList<>();
        public Map<String, Acc> accounts = new HashMap<>();
        public Map<String, Biz> businesses = new LinkedHashMap<>();
        public Map<String, Double> supply = new HashMap<>();
        public Map<String, Long> marketQuotes = new HashMap<>();
        public Map<String, Long> dailyMarketFlow = new HashMap<>();
        public Map<String, Trader> traders = new LinkedHashMap<>();
        public List<NpcOrder> npcOrders = new ArrayList<>();
        public String marketNews = "Торговцы готовят новые предложения";
        public long caravanUntil = -1;
    }
    public static class NpcOrder {
        public String id, traderId, itemId, claimedBy = "";
        public int amount, delivered;
        public long reward, paid, escrow, expiresDay;
    }
    public static class Trader {
        public String id, name, specialty, entity = "";
        public long capital = 12000;
        public int stock = 80;
        public Trader() {}
        public Trader(String i, String n, String s, long c, int st) { id=i; name=n; specialty=s; capital=c; stock=st; }
    }
    public static class Acc {
        public long wallet = 0, bank = 0, earned = 0, spent = 0, lastDaily = -1;
        public int level = 1, xp = 0, rep = 0, streak = 0;
        public boolean init = false;
        public String job = "none";
        public double fundUnits = 0; public long fundInvested = 0;
        public Contract contract;
        public Map<String, Integer> jobXp = new HashMap<>();
        public Map<String, Integer> jobLvl = new HashMap<>();
        public Map<String, Integer> traderRep = new HashMap<>();
        public String activeNpcOrder = "";
        public String selectedTrader = "farmer";
        public Set<String> milestones = new HashSet<>();
    }
    public static class Biz {
        public String id, owner, type, dim, entity;
        public int x, y, z, level = 1;
        public long pending = 0, invested = 0, insuredUntil = -1;
        public boolean broken = false;
        public boolean owns(ServerPlayerEntity p) { return p.getUuidAsString().equals(owner); }
    }
    public static class Contract { public String type, target; public int need, progress, rep, tier; public long reward; }
    public static class Snap {
        public long wallet, bank, income, day, earned, spent, fundValue, fundInvested;
        public int level, xp, xpNeed, rep, slots, bizCount, worldLevel;
        public long worldXp, worldXpNeed;
        public double fundNav;
        public String event = "NONE", contract = "нет", job = "none", jobName = "—", marketNews = "";
        public String activeNpcOrder = "", selectedTrader = "farmer";
        public String walletText = "0", bankText = "0", incomeText = "0", hudSub = "Ур. 1";
        public boolean canDaily, contractReady;
        public List<String> hot = new ArrayList<>();
        public List<Row> rows = new ArrayList<>();
        public List<TraderRow> traders = new ArrayList<>();
        public List<OrderRow> orders = new ArrayList<>();
        public List<BizRow> biz = new ArrayList<>();
        public List<TypeRow> types = new ArrayList<>();
        public List<JobRow> jobs = new ArrayList<>();
    }
    public static class Row { public String id, name; public double sell, buy; public boolean hot; }
    public static class TraderRow { public String id, name, specialty; public long capital; public int stock, reputation, daysLeft; public boolean selected; }
    public static class OrderRow { public String id, trader, item, itemId; public int amount, delivered, daysLeft; public long reward; public boolean mine, claimed; }
    public static class BizRow { public String id, name; public int level; public long pending, up, fix, ins, insured; public boolean broken; }
    public static class TypeRow { public String id, name; public long cost, income; }
    public static class JobRow { public String id, name, desc; public int lvl, xp, need; public boolean active; }

    // ======================= КОНТЕНТ =======================
    public static class Content {
        public static final Item COIN = item("coin", new Item.Settings().maxCount(64));
        public static final Item BANKNOTE = item("banknote", new Item.Settings().maxCount(64));
        public static final Item CHEQUE = item("cheque", new Item.Settings().maxCount(64).rarity(Rarity.UNCOMMON));
        public static final Item CARD = item("bank_card", new Item.Settings().maxCount(1).rarity(Rarity.RARE));
        public static final Item LICENSE = item("license", new Item.Settings().maxCount(1).rarity(Rarity.RARE));
        public static final Block REGISTER = block("cash_register");
        public static final Block ATM = block("atm");
        public static final Block TERMINAL = block("market_terminal");
        public static final Block COUNTER = block("counter");
        public static final EntityType<Merchant> MERCHANT = Registry.register(Registries.ENTITY_TYPE, id("merchant"),
                EntityType.Builder.create(Merchant::new, SpawnGroup.CREATURE)
                        .dimensions(0.6f, 1.95f).eyeHeight(1.7f).maxTrackingRange(32).build("merchant"));
        private static Item item(String n, Item.Settings s) { return Registry.register(Registries.ITEM, id(n), new Item(s)); }
        private static Block block(String n) {
            Block b = Registry.register(Registries.BLOCK, id(n), new Block(AbstractBlock.Settings.copy(Blocks.OAK_PLANKS).strength(2.0f)));
            Registry.register(Registries.ITEM, id(n), new BlockItem(b, new Item.Settings()));
            return b;
        }
        public static void init() {
            FabricDefaultAttributeRegistry.register(MERCHANT, Merchant.attributes());
            ItemGroupEvents.modifyEntriesEvent(ItemGroups.INGREDIENTS).register(e -> { e.add(COIN); e.add(BANKNOTE); e.add(CHEQUE); });
            ItemGroupEvents.modifyEntriesEvent(ItemGroups.TOOLS).register(e -> { e.add(CARD); e.add(LICENSE); });
            ItemGroupEvents.modifyEntriesEvent(ItemGroups.FUNCTIONAL).register(e -> { e.add(REGISTER); e.add(ATM); e.add(TERMINAL); e.add(COUNTER); });
        }
    }

    // ======================= NPC =======================
    public static class Merchant extends PathAwareEntity {
        private String kind = "buyer";
        public Merchant(EntityType<? extends PathAwareEntity> type, World world) {
            super(type, world); setPersistent(); setCanPickUpLoot(false);
        }
        public void setKind(String k) { kind = k; }
        public static DefaultAttributeContainer.Builder attributes() {
            return MobEntity.createMobAttributes()
                    .add(EntityAttributes.GENERIC_MAX_HEALTH, 20.0)
                    .add(EntityAttributes.GENERIC_MOVEMENT_SPEED, 0.2)
                    .add(EntityAttributes.GENERIC_FOLLOW_RANGE, 16.0);
        }
        @Override protected void initGoals() {
            goalSelector.add(1, new SwimGoal(this));
            goalSelector.add(2, new LookAtEntityGoal(this, PlayerEntity.class, 8.0f));
            // Traders now visibly move around the square instead of standing frozen.
            goalSelector.add(5, new WanderAroundFarGoal(this, 0.65));
            goalSelector.add(6, new LookAroundGoal(this));
        }
        private int lastRoutineCheck = -1;
        @Override public void tick() {
            super.tick();
            if (getWorld().isClient || age % 40 != 0) return;
            int dayTime = (int) (getWorld().getTimeOfDay() % 24000L);
            int bucket = dayTime / 1000;
            if (bucket == lastRoutineCheck) return;
            lastRoutineCheck = bucket;
            boolean trader = kind.startsWith("trader:");
            com.econgrowth.common.npc.NpcRoutine.Activity activity =
                    com.econgrowth.common.npc.NpcRoutine.at(dayTime, true, trader);
            // NPCs stop roaming overnight and during the trip home; during work,
            // shopping and social hours the wander/look goals remain active.
            if (activity == com.econgrowth.common.npc.NpcRoutine.Activity.SLEEP
                    || activity == com.econgrowth.common.npc.NpcRoutine.Activity.RETURN_HOME) {
                getNavigation().stop();
            }
        }
        @Override public ActionResult interactMob(PlayerEntity player, Hand hand) {
            if (getWorld().isClient) return ActionResult.SUCCESS;
            String tab = "market";
            if (kind.startsWith("trader:")) {
                Econ.acc(player.getUuid()).selectedTrader = kind.substring("trader:".length());
                Econ.saveDirty = true;
                tab = "traders";
            } else if (kind.equals("banker")) tab = "bank";
            if (player instanceof ServerPlayerEntity sp && ServerPlayNetworking.canSend(sp, OpenGuiPayload.ID))
                ServerPlayNetworking.send(sp, new OpenGuiPayload(tab));
            Econ.dirty = true; Econ.wantFull = true;
            return ActionResult.SUCCESS;
        }
        @Override public void writeCustomDataToNbt(NbtCompound nbt) { super.writeCustomDataToNbt(nbt); nbt.putString("EconKind", kind); }
        @Override public void readCustomDataFromNbt(NbtCompound nbt) {
            super.readCustomDataFromNbt(nbt); kind = nbt.contains("EconKind") ? nbt.getString("EconKind") : "buyer";
        }
    }

    // ======================= ПОСТРОЙКИ =======================
    public static class Build {
        // L — массив слоёв по высоте; каждый слой — массив строк (XZ-плоскость)
        private static final String[][] L = {
            { // слой 0 — пол
                "PPPPPPP","PPPPPPP","PPPPPPP","PPPPPPP","PPPPPPP","PPPPPPP","PPPPPPP"
            },
            { // слой 1 — стены нижние
                "L#####L","#.....#","#.....#","#.....#","#CRTA.#","#.....#","L.....L"
            },
            { // слой 2 — стены средние
                "LWWWWWL","W.....W","W.....W","W.....W","W.....W","W.....W","L.....L"
            },
            { // слой 3 — стены верхние
                "SSSSSSS","SSSSSSS","SSSSSSS","SSSSSSS","SSSSSSS","SSSSSSS","SSSSSSS"
            },
            { // слой 4 — фонари/крыша
                "l.....l",".......",".......",".......",".......",".......","l.....l"
            }
        };
        private static Block pal(char c, Block accent) {
            switch (c) {
                case 'P': return Blocks.OAK_PLANKS;
                case 'L': return Blocks.OAK_LOG;
                case 'W': return Blocks.OAK_WOOD;
                case 'S': return Blocks.STONE_SLAB;
                case 'l': return Blocks.LANTERN;
                case '#': return Blocks.GLASS_PANE;
                case 'C': return Content.COUNTER;
                case 'R': return Content.REGISTER;
                case 'T': return Content.TERMINAL;
                case 'A': return Content.ATM;
                default: return Blocks.AIR;
            }
        }
        public static void shop(ServerWorld w, BlockPos o, Block accent) {
            for (int ly = 0; ly < L.length; ly++) {
                String[] layer = L[ly];
                for (int lz = 0; lz < layer.length; lz++) {
                    String row = layer[lz];
                    for (int lx = 0; lx < row.length(); lx++) {
                        char c = row.charAt(lx);
                        if (c == '.') continue;
                        BlockPos p = o.add(lx, ly, lz);
                        w.setBlockState(p, pal(c, accent).getDefaultState(), 3);
                    }
                }
            }
        }
    }

    // ======================= ЭКОНОМИКА =======================
    public static class Econ {
        private static final Set<Block> ORES = Set.of(Blocks.COAL_ORE,Blocks.IRON_ORE,Blocks.COPPER_ORE,Blocks.GOLD_ORE,
                Blocks.REDSTONE_ORE,Blocks.LAPIS_ORE,Blocks.DIAMOND_ORE,Blocks.EMERALD_ORE,
                Blocks.DEEPSLATE_COAL_ORE,Blocks.DEEPSLATE_IRON_ORE,Blocks.DEEPSLATE_COPPER_ORE,
                Blocks.DEEPSLATE_GOLD_ORE,Blocks.DEEPSLATE_REDSTONE_ORE,Blocks.DEEPSLATE_LAPIS_ORE,
                Blocks.DEEPSLATE_DIAMOND_ORE,Blocks.DEEPSLATE_EMERALD_ORE,Blocks.NETHER_GOLD_ORE,
                Blocks.NETHER_QUARTZ_ORE,Blocks.ANCIENT_DEBRIS);
        private static final Set<Block> LOGS = Set.of(Blocks.OAK_LOG,Blocks.BIRCH_LOG,Blocks.SPRUCE_LOG,
                Blocks.JUNGLE_LOG,Blocks.ACACIA_LOG,Blocks.DARK_OAK_LOG,Blocks.MANGROVE_LOG,Blocks.CHERRY_LOG);
        private static final String[] JOBS = {"none","farmer","miner","lumber","hunter","merchant","banker"};
        private static final String[] JOB_NAMES = {"Нет","Фермер","Шахтёр","Лесоруб","Охотник","Торговец","Банкир"};
        private static final String[] JOB_DESC = {
                "Базовый уровень","Урожай платит ×2","Руда платит ×3","Деревья платят ×4",
                "Мобы платят ×3","Рыночные комиссии −20%","Процент по вкладу ×2"};

        public static Save save = new Save();
        public static boolean dirty = true, saveDirty = true, priceDirty = true, wantFull = false;
        public static Snap snap = new Snap();
        public static int rev = 0;
        public static MinecraftServer server = null;

        public static Acc acc(UUID u) { return acc(u.toString()); }
        public static Acc acc(String u) {
            Acc a = save.accounts.get(u);
            if (a == null) {
                a = new Acc(); a.wallet = cfg.startWallet; a.lastDaily = -1; a.init = true;
                save.accounts.put(u, a); saveDirty = true;
            }
            return a;
        }

        public static ServerPlayerEntity host() {
            if (server == null) return null;
            for (ServerPlayerEntity p : server.getPlayerManager().getPlayerList()) return p;
            return null;
        }
        public static int slots(Acc a) {
            int s = 1 + a.level / 2; if (s > cfg.maxBusinesses) s = cfg.maxBusinesses;
            if (a.rep >= 20) s++; if (a.rep >= 50) s++;
            return s;
        }
        public static int xpNeed(int lvl) { return 100 + lvl * lvl * 30; }
        public static int jobLvl(Acc a, String j) { return a.jobLvl.getOrDefault(j, 1); }
        private static long clamp(double v, long lo, long hi) { return (long) Math.max(lo, Math.min(hi, v)); }
        private static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }
        public static String fmt(long v) {
            if (v >= 1000000L) return String.format("%.1fM", v / 1000000.0);
            if (v >= 1000L) return String.format("%.1fK", v / 1000.0);
            return Long.toString(v);
        }
        public static String fmt(double v) { return String.format("%.1f", v); }
        public static void msg(ServerPlayerEntity p, String m) { p.sendMessage(Text.literal("§6[Econ] §f" + m), false); }

        private static Item item(String id) {
            Identifier i = Identifier.tryParse(id);
            if (i == null) return null;
            return Registries.ITEM.get(i);
        }
        private static long marketQuote(String id) {
            Double base = cfg.prices.get(id); if (base == null) return 0L;
            // Store only the underlying market quote. Inflation and temporary events
            // are presentation modifiers and must never compound into tomorrow's base.
            long baseUnits = Math.max(1L, Math.round(base * 100.0));
            long stock = Math.max(0L, Math.round(save.supply.getOrDefault(id, 400.0)));
            long flow = save.dailyMarketFlow == null ? 0L : save.dailyMarketFlow.getOrDefault(id, 0L);
            long previous = save.marketQuotes == null ? baseUnits : save.marketQuotes.getOrDefault(id, baseUnits);
            return com.econgrowth.common.market.MarketPriceEngine.nextPrice(
                    baseUnits, previous, stock, 400L, flow, 500L,
                    Math.max(1L, baseUnits / 5L), Math.max(baseUnits, baseUnits * 5L));
        }
        private static double price(String id) {
            Double base = cfg.prices.get(id); if (base == null) return 0;
            double result = (marketQuote(id) / 100.0) * save.inflation * eventMult();
            if (save.hot.contains(id)) result *= 1.12;
            return Math.max(base * 0.2, Math.min(base * 5.0, result));
        }
        private static double buyPrice(String id) { return price(id) * cfg.buyMarkup; }
        private static double eventMult() {
            if (save.event.equals("BOOM")) return 1.25;
            if (save.event.equals("CRISIS")) return 0.7;
            return 1.0;
        }

        private static void gain(Acc a, long xp) {
            a.xp += xp;
            while (a.xp >= xpNeed(a.level)) { a.xp -= xpNeed(a.level); a.level++; dirty = true; }
        }
        private static long worldXpNeed() { return 250L + Math.max(1, save.worldLevel) * 150L; }
        private static void gainWorld(ServerPlayerEntity p, long xp) {
            if (xp <= 0) return;
            if (save.worldLevel < 1) save.worldLevel = 1;
            save.worldXp += xp;
            while (save.worldLevel < 100 && save.worldXp >= worldXpNeed()) {
                save.worldXp -= worldXpNeed();
                save.worldLevel++;
                save.marketNews = "Мировой рынок достиг уровня " + save.worldLevel;
                msg(p, "§6Уровень мирового рынка повышен до " + save.worldLevel + "! Торговцы расширили оборот.");
                dirty = true; saveDirty = true;
            }
        }

        public static void start(MinecraftServer s) {
            server = s;
            try {
                Path p = s.getRunDirectory().resolve("world/econgrowth.dat");
                if (Files.exists(p)) { save = GSON.fromJson(Files.readString(p), Save.class); }
            } catch (Exception e) { LOG.error("load", e); }
            if (save.accounts == null) save.accounts = new HashMap<>();
            if (save.businesses == null) save.businesses = new LinkedHashMap<>();
            if (save.supply == null) save.supply = new HashMap<>();
            if (save.marketQuotes == null) save.marketQuotes = new HashMap<>();
            if (save.dailyMarketFlow == null) save.dailyMarketFlow = new HashMap<>();
            if (save.npcOrders == null) save.npcOrders = new ArrayList<>();
            initTraders();
            updateCaravan(false);
            refreshNpcOrders();
            spawnTraders(s);
            if (save.accounts.isEmpty() && !s.getPlayerManager().getPlayerList().isEmpty()) {
                acc(s.getPlayerManager().getPlayerList().get(0).getUuid());
            }
        }
        private static void initTraders() {
            if (save.traders == null) save.traders = new LinkedHashMap<>();
            if (save.traders.isEmpty()) {
                save.traders.put("farmer", new Trader("farmer", "Марта Зерновая", "Фермер • еда и урожай", 18000, 120));
                save.traders.put("miner", new Trader("miner", "Бруно Меднорук", "Шахтёр • руда и слитки", 26000, 90));
                save.traders.put("forester", new Trader("forester", "Эльза Сосновая", "Лесоруб • древесина и стройматериалы", 14000, 110));
                save.traders.put("hunter", new Trader("hunter", "Ренард Следопыт", "Охотник • дроп и редкости", 22000, 75));
                saveDirty = true;
            }
        }
        private static void spawnTraders(MinecraftServer server) {
            ServerWorld world = server.getOverworld();
            BlockPos center = world.getSpawnPos();
            int[][] offsets = {{5,0},{-5,0},{0,5},{0,-5},{8,8}};
            int index = 0;
            for (Trader trader : save.traders.values()) {
                if (trader.entity != null && !trader.entity.isEmpty()) { index++; continue; }
                int x = center.getX() + offsets[index % offsets.length][0];
                int z = center.getZ() + offsets[index % offsets.length][1];
                int y = world.getTopY(Heightmap.Type.MOTION_BLOCKING_NO_LEAVES, x, z);
                Merchant npc = Content.MERCHANT.create(world);
                if (npc != null) {
                    npc.refreshPositionAndAngles(x + 0.5, y + 1, z + 0.5, 180f, 0f);
                    npc.setKind("trader:" + trader.id);
                    npc.setCustomName(Text.literal("§6" + trader.name + " §7• торговец"));
                    npc.setCustomNameVisible(true); npc.setPersistent(); npc.setInvulnerable(true);
                    if (world.spawnEntity(npc)) { trader.entity = npc.getUuidAsString(); saveDirty = true; }
                }
                index++;
            }
        }
        public static void stop(MinecraftServer s) { persist(); server = null; }
        public static void tick(MinecraftServer s) {
            long worldTick = s.getOverworld().getTime();
            long now = s.getOverworld().getTimeOfDay();
            long day = now / 24000L;
            if (day > save.day) { save.day = day; newDay(); dirty = true; saveDirty = true; }
            // Batch disk writes: never serialize the complete world economy every tick.
            if (saveDirty && worldTick % 200L == 0L) persist();
            if (dirty) { dirty = false; publish(); }
        }
        public static void join(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid());
            if (!a.init) { a.init = true; msg(p, "Добро пожаловать! Начальный баланс: " + cfg.startWallet + " ₭"); }
            dirty = true; wantFull = true;
        }
        public static void persist() {
            if (!saveDirty || server == null) return;
            try {
                Path p = server.getRunDirectory().resolve("world/econgrowth.dat");
                Files.writeString(p, GSON.toJson(save)); saveDirty = false;
            } catch (Exception e) { LOG.error("save", e); }
        }

        private static boolean spend(ServerPlayerEntity p, long amount, String why) {
            Acc a = acc(p.getUuid());
            if (amount <= 0) { msg(p, "Сумма должна быть положительной."); return false; }
            if (a.wallet + a.bank < amount) { msg(p, "Недостаточно средств (" + fmt(amount) + " ₭)"); return false; }
            long charged = amount;
            if (a.wallet >= amount) a.wallet -= amount; else { amount -= a.wallet; a.wallet = 0; a.bank -= amount; }
            // Record the full transaction, not only the bank-funded remainder.
            a.spent += charged; a.lastDaily = save.day; saveDirty = true; return true;
        }
        private static void earn(ServerPlayerEntity p, long amount, String why) {
            if (amount <= 0) return;
            Acc a = acc(p.getUuid()); a.wallet += amount; a.earned += amount;
            gain(a, (int) Math.max(1, amount / 20));
            gainWorld(p, Math.max(1, amount / 100));
            saveDirty = true;
        }

        private static void gather(ServerPlayerEntity p, Acc a, String job, long base, int multIfActive) {
            int m = a.job.equals(job) ? multIfActive : 1;
            long g = base * m * jobLvl(a, job);
            if (g <= 0) return;
            earn(p, g, job);
            a.jobXp.merge(job, m, Integer::sum);
            if (a.jobXp.get(job) >= 100 * jobLvl(a, job)) {
                a.jobXp.put(job, 0); a.jobLvl.merge(job, 1, Integer::sum);
                msg(p, JOB_NAMES[Arrays.asList(JOBS).indexOf(job)] + " → уровень " + jobLvl(a, job));
            }
        }

        public static double traderMultiplier(String trader, String itemId) {
            String path = itemId.startsWith("minecraft:") ? itemId.substring(10) : itemId;
            boolean food = cfg.food.contains(itemId) || path.contains("bread") || path.contains("cooked_") || path.contains("apple") || path.contains("berries");
            boolean ore = path.contains("ore") || path.endsWith("_ingot") || path.equals("coal") || path.equals("diamond") || path.equals("emerald") || path.equals("redstone");
            boolean wood = path.endsWith("_log") || path.endsWith("_planks") || path.equals("stick") || path.equals("bamboo");
            boolean hunt = path.contains("leather") || path.contains("feather") || path.contains("bone") || path.contains("string") || path.contains("rotten_flesh") || path.contains("spider_eye");
            return switch (trader) {
                case "farmer" -> food ? 1.28 : 0.72;
                case "miner" -> ore ? 1.30 : 0.70;
                case "forester" -> wood ? 1.32 : 0.68;
                case "hunter" -> hunt ? 1.30 : 0.70;
                case "caravan" -> (path.contains("diamond") || path.contains("emerald") || path.contains("ancient_debris")
                        || path.contains("netherite") || path.contains("amethyst") || path.contains("echo_shard")
                        || path.contains("heart_of_the_sea")) ? 1.55 : 0.62;
                default -> 1.0;
            };
        }
        private static String itemName(String itemId) {
            Item it = item(itemId); return it == null ? itemId : it.getName().getString();
        }
        private static void refreshNpcOrders() {
            if (save.npcOrders == null) save.npcOrders = new ArrayList<>();
            for (NpcOrder expired : new ArrayList<>(save.npcOrders)) {
                if (expired == null || expired.expiresDay < save.day || expired.delivered >= expired.amount) {
                    if (expired != null && expired.escrow > expired.paid) {
                        Trader ownerTrader = save.traders.get(expired.traderId);
                        if (ownerTrader != null) ownerTrader.capital = Math.min(80000, ownerTrader.capital + expired.escrow - expired.paid);
                    }
                    if (expired != null && expired.claimedBy != null) {
                        Acc owner = save.accounts.get(expired.claimedBy);
                        if (owner != null && expired.id != null && expired.id.equals(owner.activeNpcOrder)) owner.activeNpcOrder = "";
                    }
                    save.npcOrders.remove(expired);
                }
            }
            Random random = new Random(save.day * 104729L + 0x51A7L);
            for (Trader trader : save.traders.values()) {
                boolean exists = save.npcOrders.stream().anyMatch(o -> o.traderId.equals(trader.id));
                if (exists || trader.capital < 250 || trader.stock <= 0) continue;
                List<String> candidates = new ArrayList<>();
                for (String id : cfg.prices.keySet()) if (item(id) != null && traderMultiplier(trader.id, id) > 1.05) candidates.add(id);
                if (candidates.isEmpty()) continue;
                Collections.shuffle(candidates, random);
                String chosen = candidates.get(0);
                double unit = Math.max(1, price(chosen) * traderMultiplier(trader.id, chosen));
                int amount = Math.max(1, Math.min(24, (int)(trader.capital / Math.max(1, unit * 1.12))));
                amount = Math.min(amount, 6 + random.nextInt(13) + Math.max(0, save.worldLevel - 1));
                amount = Math.min(amount, trader.stock);
                long reward = Math.max(1, Math.round(unit * amount * 1.12));
                if (reward > trader.capital) {
                    amount = (int)Math.max(1, trader.capital / Math.max(1, Math.round(unit * 1.12)));
                    reward = Math.max(1, Math.round(unit * amount * 1.12));
                }
                NpcOrder order = new NpcOrder();
                order.id = trader.id + "_" + save.day + "_" + (save.seq++);
                order.traderId = trader.id; order.itemId = chosen; order.amount = amount;
                order.reward = Math.min(trader.capital, reward);
                order.escrow = order.reward; trader.capital -= order.escrow;
                order.expiresDay = save.day + 2 + random.nextInt(3);
                save.npcOrders.add(order);
            }
            saveDirty = true;
        }
        public static void acceptNpcOrder(ServerPlayerEntity p, String id) {
            Acc a = acc(p.getUuid());
            if (a.activeNpcOrder != null && !a.activeNpcOrder.isEmpty()) { msg(p, "Сначала выполни или отмени уже взятый заказ."); return; }
            for (NpcOrder o : save.npcOrders) if (o.id.equals(id)) {
                if (o.expiresDay < save.day) { msg(p, "Срок заказа истёк."); return; }
                if (o.claimedBy != null && !o.claimedBy.isEmpty()) { msg(p, "Этот заказ уже взял другой игрок."); return; }
                o.claimedBy = p.getUuidAsString(); a.activeNpcOrder = o.id;
                saveDirty = true; dirty = true;
                msg(p, "Заказ торговца принят: принеси " + o.amount + " × " + itemName(o.itemId) + ".");
                return;
            }
            msg(p, "Такого заказа больше нет.");
        }
        public static void deliverNpcOrder(ServerPlayerEntity p, String id, int count) {
            Acc a = acc(p.getUuid());
            if (!id.equals(a.activeNpcOrder)) { msg(p, "Это не твой активный заказ."); return; }
            NpcOrder order = null;
            for (NpcOrder o : save.npcOrders) if (o.id.equals(id)) { order = o; break; }
            if (order == null || !p.getUuidAsString().equals(order.claimedBy)) { a.activeNpcOrder = ""; msg(p, "Заказ уже недоступен."); dirty = true; return; }
            Item wanted = item(order.itemId);
            if (wanted == null) { msg(p, "Предмет заказа недоступен."); return; }
            int have = 0; PlayerInventory inv = p.getInventory();
            for (int i=0;i<inv.size();i++) if (inv.getStack(i).isOf(wanted)) have += inv.getStack(i).getCount();
            int remaining = order.amount - order.delivered;
            int n = Math.min(Math.max(1, count), Math.min(have, remaining));
            if (n <= 0) { msg(p, "У тебя нет нужного предмета: " + itemName(order.itemId)); return; }
            Trader trader = save.traders.get(order.traderId);
            if (trader == null) { msg(p, "Торговец больше не работает."); return; }
            long payout = n == remaining ? order.escrow - order.paid : Math.max(1, order.reward * n / order.amount);
            payout = Math.min(payout, Math.max(0, order.escrow - order.paid));
            if (payout <= 0) { msg(p, "Выплата по заказу недоступна. Обратись к другому торговцу."); return; }
            inv.remove(stack -> stack.isOf(wanted), n, inv);
            order.delivered += n; order.paid += payout;
            trader.stock = Math.max(0, trader.stock - n);
            save.supply.merge(order.itemId, (double)n, Double::sum);
            save.dailyMarketFlow.merge(order.itemId, -(long)n, Long::sum);
            earn(p, payout, "npc_order");
            if (order.delivered >= order.amount) {
                if (a.traderRep == null) a.traderRep = new HashMap<>();
                a.traderRep.put(order.traderId, Math.min(20, a.traderRep.getOrDefault(order.traderId, 0) + 2));
                a.rep += 2; gain(a, 25); save.npcOrders.remove(order); a.activeNpcOrder = "";
                msg(p, "Заказ завершён! +" + fmt(payout) + " ₭ за сдачу, +2 репутации у торговца.");
            } else msg(p, "Передано " + n + " предметов. Прогресс: " + order.delivered + "/" + order.amount + ". Получено " + fmt(payout) + " ₭.");
            saveDirty = true; dirty = true; priceDirty = true;
        }
        public static void abandonNpcOrder(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid());
            for (NpcOrder o : save.npcOrders) if (o.id.equals(a.activeNpcOrder) && p.getUuidAsString().equals(o.claimedBy)) { o.claimedBy = ""; break; }
            a.activeNpcOrder = ""; saveDirty = true; dirty = true; msg(p, "Заказ отменён. Предметы не возвращаются.");
        }
        public static void traderSell(ServerPlayerEntity p, String traderId, String itemId, int count) {
            Trader t = save.traders.get(traderId); Item it = item(itemId);
            if (t == null || it == null) { msg(p, "Торговец или товар недоступен."); return; }
            int have = 0; PlayerInventory inv = p.getInventory();
            for (int i=0;i<inv.size();i++) if (inv.getStack(i).isOf(it)) have += inv.getStack(i).getCount();
            int n = Math.min(Math.max(1,count), Math.min(have, Math.max(0,t.stock)));
            if (n <= 0) { msg(p, "У торговца закончился спрос или у тебя нет товара."); return; }
            Acc account = acc(p.getUuid());
            if (account.traderRep == null) account.traderRep = new HashMap<>();
            int reputation = account.traderRep.getOrDefault(traderId, 0);
            double loyaltyBonus = 1.0 + Math.min(0.20, reputation * 0.01);
            long unit = Math.max(1, Math.round(price(itemId) * (1-cfg.salesTax) * traderMultiplier(traderId,itemId) * loyaltyBonus));
            long payout = Math.min(t.capital, unit * n);
            n = (int)Math.min(n, payout / unit);
            if (n <= 0) { msg(p, "У торговца недостаточно денег."); return; }
            inv.remove(stack -> stack.isOf(it), n, inv);
            payout = unit * n; t.capital -= payout; t.stock -= n;
            earn(p,payout,"npc_trade"); save.supply.merge(itemId,(double)n,Double::sum);
            save.dailyMarketFlow.merge(itemId, -(long)n, Long::sum);
            account.traderRep.put(traderId, Math.min(20, reputation + Math.max(1, n / 16)));
            saveDirty=true; dirty=true;
            int newRep = account.traderRep.get(traderId);
            msg(p, "Продано "+n+"× торговцу «"+t.name+"» за "+fmt(payout)+" ₭. Репутация: "+newRep+"/20");
        }
        public static void sell(ServerPlayerEntity p, String id, int cnt) {
            Item it = item(id); if (it == null) return;
            PlayerInventory inv = p.getInventory();
            int have = 0;
            for (int i = 0; i < inv.size(); i++) { ItemStack s = inv.getStack(i); if (s.getItem() == it) have += s.getCount(); }
            int n = Math.min(cnt, have); if (n <= 0) { msg(p, "Нет предмета."); return; }
            inv.remove(stack -> stack.isOf(it), n, inv);
            long sum = Math.round(price(id) * n * (1 - cfg.salesTax));
            earn(p, sum, "sell");
            save.supply.merge(id, (double) n, Double::sum);
            save.dailyMarketFlow.merge(id, -(long) n, Long::sum);
            if (save.hot.contains(id)) gain(acc(p.getUuid()), n * 5);
            dirty = true; saveDirty = true;
            msg(p, "Продано " + n + "× за " + sum + " ₭");
        }
        public static void buy(ServerPlayerEntity p, String id, int cnt) {
            Item it = item(id); if (it == null) return;
            if (cnt <= 0 || cnt > 64) { msg(p, "Некорректное количество."); return; }
            ItemStack purchase = new ItemStack(it, cnt);
            PlayerInventory inventory = p.getInventory();
            int remaining = cnt;
            for (int slot = 0; slot < inventory.size(); slot++) {
                ItemStack stack = inventory.getStack(slot);
                if (stack.isEmpty() || (stack.isOf(it) && stack.getCount() < stack.getMaxCount()))
                    remaining -= stack.isEmpty() ? Math.min(remaining, purchase.getMaxCount())
                            : Math.min(remaining, stack.getMaxCount() - stack.getCount());
                if (remaining <= 0) break;
            }
            if (remaining > 0) { msg(p, "Недостаточно места в инвентаре."); return; }
            long cost = Math.round(buyPrice(id) * cnt);
            if (!spend(p, cost, "buy")) return;
            if (!inventory.insertStack(purchase)) {
                // Capacity was prevalidated; this is a defensive rollback path.
                acc(p.getUuid()).wallet += cost;
                acc(p.getUuid()).spent = Math.max(0, acc(p.getUuid()).spent - cost);
                saveDirty = true;
                msg(p, "Покупка отменена: не удалось поместить предметы в инвентарь.");
                return;
            }
            save.supply.merge(id, -(double) cnt, Double::sum);
            save.dailyMarketFlow.merge(id, (long) cnt, Long::sum);
            dirty = true; saveDirty = true;
            msg(p, "Куплено " + cnt + "× за " + cost + " ₭");
        }
        public static void deposit(ServerPlayerEntity p, long amt) {
            Acc a = acc(p.getUuid());
            if (!spend(p, amt, "deposit")) return;
            a.bank += amt; saveDirty = true; dirty = true;
            msg(p, "Внесено " + amt + " ₭ на счёт.");
        }
        public static void withdraw(ServerPlayerEntity p, long amt) {
            Acc a = acc(p.getUuid());
            if (a.bank < amt) { msg(p, "На счёте недостаточно."); return; }
            a.bank -= amt; a.wallet += amt; saveDirty = true; dirty = true;
            msg(p, "Снято " + amt + " ₭.");
        }
        public static void cashIn(ServerPlayerEntity p) {
            long sum = 0;
            for (int i = 0; i < p.getInventory().size(); i++) {
                ItemStack s = p.getInventory().getStack(i);
                if (s.getItem() == Content.COIN) { sum += s.getCount(); s.setCount(0); }
                else if (s.getItem() == Content.BANKNOTE) { sum += 100L * s.getCount(); s.setCount(0); }
                else if (s.getItem() == Content.CHEQUE) { sum += 1000L * s.getCount(); s.setCount(0); }
            }
            if (sum == 0) { msg(p, "В инвентаре нет наличных."); return; }
            earn(p, sum, "cash_in");
            msg(p, "Внесено " + sum + " ₭ наличными.");
        }
        public static void cashOut(ServerPlayerEntity p, long amt) {
            Acc a = acc(p.getUuid());
            if (a.wallet < amt) { msg(p, "Недостаточно в кошельке."); return; }
            long cheques = amt / 1000, banknotes = (amt % 1000) / 100, coins = amt % 100;
            if (cheques > 0) p.getInventory().insertStack(new ItemStack(Content.CHEQUE, (int) cheques));
            if (banknotes > 0) p.getInventory().insertStack(new ItemStack(Content.BANKNOTE, (int) banknotes));
            if (coins > 0) p.getInventory().insertStack(new ItemStack(Content.COIN, (int) coins));
            a.wallet -= amt; a.spent += amt; saveDirty = true; dirty = true;
            msg(p, "Обналичено " + amt + " ₭.");
        }

        public static void setJob(ServerPlayerEntity p, String j) {
            if (!Arrays.asList(JOBS).contains(j)) { msg(p, "Нет такой профессии."); return; }
            Acc a = acc(p.getUuid()); a.job = j; saveDirty = true; dirty = true;
            msg(p, "Профессия: " + JOB_NAMES[Arrays.asList(JOBS).indexOf(j)]);
        }

        public static void daily(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid());
            if (a.lastDaily == save.day) { msg(p, "Бонус уже получен сегодня."); return; }
            long r = Math.round(cfg.dailyBase * (1 + a.level * 0.25) * (1 + a.streak * 0.05));
            a.lastDaily = save.day; a.streak = Math.min(a.streak + 1, 30);
            earn(p, r, "daily"); a.rep++; msg(p, "Бонус " + fmt(r) + " ₭, серия дней: " + a.streak);
        }

        public static void fundBuy(ServerPlayerEntity p, long amount) {
            if (!spend(p, amount, "fund")) return;
            Acc a = acc(p.getUuid());
            a.fundUnits += amount / (save.fundNav * (1 + cfg.fundFee)); a.fundInvested += amount;
            dirty = true; saveDirty = true;
            msg(p, "Куплено паёв на " + fmt(amount) + " ₭ по курсу " + String.format("%.1f", save.fundNav));
        }
        public static void fundSell(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid());
            if (a.fundUnits <= 0) { msg(p, "Паёв нет."); return; }
            long gross = Math.round(a.fundUnits * save.fundNav * (1 - cfg.fundFee));
            long profit = gross - a.fundInvested;
            a.fundUnits = 0; a.fundInvested = 0; earn(p, gross, "fund");
            msg(p, "Продано паёв на " + fmt(gross) + " ₭ (" + (profit >= 0 ? "+" : "") + fmt(profit) + ")");
        }

        private static double agglom(Biz b) {
            int near = 0;
            for (Biz o : save.businesses.values())
                if (o != b && o.dim.equals(b.dim) && Math.abs(o.x - b.x) < 128 && Math.abs(o.z - b.z) < 128) near++;
            return 1.0 + 0.05 * Math.min(near, 6);
        }
        public static long income(Biz b, Acc o) {
            Cfg.Biz t = cfg.business.get(b.type); if (t == null || b.broken) return 0;
            return Math.round(t.income * b.level * (1 + o.rep / 200.0) * agglom(b) * save.inflation * eventMult());
        }
        public static long upCost(Biz b) { Cfg.Biz t = cfg.business.get(b.type); return t == null ? 0 : Math.round(t.cost * 0.6 * b.level); }
        public static long fixCost(Biz b) { Cfg.Biz t = cfg.business.get(b.type); return t == null ? 0 : Math.round(t.cost * 0.2); }
        public static long insCost(Biz b) { Cfg.Biz t = cfg.business.get(b.type); return t == null ? 0 : Math.round(t.cost * 0.05); }

        public static void buyBiz(ServerPlayerEntity p, String type) {
            Cfg.Biz t = cfg.business.get(type); if (t == null) return;
            Acc a = acc(p.getUuid());
            int owned = 0; for (Biz b : save.businesses.values()) if (b.owns(p)) owned++;
            if (owned >= slots(a)) { msg(p, "Лимит бизнесов (" + slots(a) + "). Качай уровень."); return; }
            ServerWorld w = (ServerWorld) p.getWorld();
            BlockPos ahead = p.getBlockPos().offset(p.getHorizontalFacing(), 6);
            if (!w.isChunkLoaded(ahead)) { msg(p, "Чанк не загружен."); return; }
            int y = w.getTopY(Heightmap.Type.MOTION_BLOCKING_NO_LEAVES, ahead.getX(), ahead.getZ());
            BlockPos o = new BlockPos(ahead.getX() - 3, y, ahead.getZ() - 2);
            if (!spend(p, t.cost, "biz")) return;
            Build.shop(w, o, Registries.BLOCK.get(Identifier.of(t.accent)));
            Merchant npc = Content.MERCHANT.create(w);
            String ent = "";
            if (npc != null) {
                npc.refreshPositionAndAngles(o.getX() + 3.5, o.getY() + 1, o.getZ() + 2.5, 180f, 0f);
                npc.setKind("buyer");
                npc.setCustomName(Text.literal("§6" + t.name + "§r • торговец"));
                npc.setCustomNameVisible(true); npc.setPersistent(); npc.setInvulnerable(true);
                w.spawnEntity(npc); ent = npc.getUuidAsString();
            }
            Biz b = new Biz();
            b.id = "b" + (++save.seq); b.owner = p.getUuidAsString(); b.type = type;
            b.dim = w.getRegistryKey().getValue().toString();
            b.x = o.getX(); b.y = o.getY(); b.z = o.getZ(); b.invested = t.cost; b.entity = ent;
            save.businesses.put(b.id, b); a.rep += 3; dirty = true; saveDirty = true;
            msg(p, t.name + " открыт! Доход ≈ " + fmt(income(b, a)) + " ₭/день.");
        }
        public static void upgradeBiz(ServerPlayerEntity p, String id) {
            Biz b = save.businesses.get(id); if (b == null || !b.owns(p)) return;
            if (b.level >= 5) { msg(p, "Максимальный уровень (авто-сбор выручки включён)."); return; }
            long c = upCost(b); if (!spend(p, c, "up")) return;
            b.level++; b.invested += c; dirty = true; saveDirty = true;
            msg(p, "Уровень " + b.level + (b.level == 5 ? " — выручка теперь приходит сама!" : ""));
        }
        public static void repairBiz(ServerPlayerEntity p, String id) {
            Biz b = save.businesses.get(id); if (b == null || !b.owns(p) || !b.broken) return;
            if (!spend(p, fixCost(b), "fix")) return; b.broken = false; dirty = true; saveDirty = true; msg(p, "Отремонтировано.");
        }
        public static void insureBiz(ServerPlayerEntity p, String id) {
            Biz b = save.businesses.get(id); if (b == null || !b.owns(p)) return;
            if (!spend(p, insCost(b), "ins")) return;
            b.insuredUntil = save.day + 5; dirty = true; saveDirty = true; msg(p, "Застрахован на 5 дней.");
        }
        public static void sellBiz(ServerPlayerEntity p, String id) {
            Biz b = save.businesses.get(id); if (b == null || !b.owns(p)) return;
            if (b.entity != null && !b.entity.isEmpty()) {
                Identifier dim = Identifier.tryParse(b.dim);
                if (dim != null) {
                    ServerWorld w = server.getWorld(RegistryKey.of(RegistryKeys.WORLD, dim));
                    if (w != null) { Entity e = w.getEntity(UUID.fromString(b.entity)); if (e != null) e.discard(); }
                }
            }
            earn(p, b.invested / 2, "sellbiz"); save.businesses.remove(id); dirty = true; saveDirty = true;
            msg(p, "Бизнес продан за 50% вложений (здание осталось).");
        }
        public static void collect(ServerPlayerEntity p) {
            long sum = 0;
            for (Biz b : save.businesses.values()) if (b.owns(p)) { sum += b.pending; b.pending = 0; }
            if (sum == 0) { msg(p, "Собирать нечего."); return; }
            earn(p, sum, "collect"); msg(p, "Выручка: " + fmt(sum) + " ₭");
        }

        public static String contractText(Contract c) {
            if (c == null) return "нет";
            String what = c.type.equals("DELIVER") ? "продать " + c.need + "× " + c.target
                    : c.type.equals("KILL") ? "убить " + c.need + " мобов" : "добыть " + c.need + " руды";
            return "[" + c.tier + "★] " + what + " → " + fmt(c.reward) + " ₭ (" + c.progress + "/" + c.need + ")";
        }
        public static void acceptContract(ServerPlayerEntity p, int tier) {
            Acc a = acc(p.getUuid()); if (a.contract != null) { msg(p, "Сначала закрой текущий."); return; }
            tier = Math.max(1, Math.min(3, tier));
            double mul = tier == 1 ? 1.0 : tier == 2 ? 1.8 : 3.2;
            Random r = new Random(p.getUuid().getMostSignificantBits() ^ (save.day * 0x9E3779B97F4A7C15L) ^ (a.xp * 31L) ^ tier);
            Contract c = new Contract(); c.tier = tier;
            c.type = new String[]{"DELIVER", "KILL", "MINE"}[r.nextInt(3)];
            int base = c.type.equals("DELIVER") ? 16 + r.nextInt(48) : c.type.equals("KILL") ? 8 + r.nextInt(20) : 10 + r.nextInt(25);
            c.need = (int) Math.round(base * mul);
            c.target = c.type.equals("DELIVER") ? cfg.deliverPick(r) : "";
            c.reward = Math.round((300 + 120L * a.level) * (0.8 + r.nextDouble() * 0.8) * mul);
            c.rep = (2 + r.nextInt(4)) * tier; a.contract = c; dirty = true; saveDirty = true;
            msg(p, "Заказ: " + contractText(c));
        }
        public static void claimContract(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid()); Contract c = a.contract;
            if (c == null || c.progress < c.need) { msg(p, "Заказ не выполнен."); return; }
            a.contract = null; a.rep += c.rep; earn(p, c.reward, "contract");
            msg(p, "Заказ закрыт: +" + fmt(c.reward) + " ₭, +" + c.rep + " репутации");
        }
        public static void rerollContract(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid()); int tier = a.contract == null ? 1 : a.contract.tier;
            if (!spend(p, 50, "reroll")) return;
            a.contract = null; a.xp += 7; acceptContract(p, tier);
        }

        private static void mile(ServerPlayerEntity p, Acc a, String name, boolean ok, long reward) {
            if (ok && a.milestones.add(name)) { earn(p, reward, "milestone"); a.rep += 2; msg(p, "Веха «" + name + "»: +" + fmt(reward) + " ₭"); }
        }
        private static void milestones(ServerPlayerEntity p, Acc a, int bizCount) {
            mile(p, a, "Первая тысяча", a.earned >= 1000, 250);
            mile(p, a, "Десять тысяч", a.earned >= 10000, 1500);
            mile(p, a, "Сто тысяч", a.earned >= 100000, 12000);
            mile(p, a, "Первое дело", bizCount >= 1, 500);
            mile(p, a, "Сеть из трёх", bizCount >= 3, 4000);
            mile(p, a, "Империя", bizCount >= 5, 20000);
            mile(p, a, "Уровень 5", a.level >= 5, 1000);
            mile(p, a, "Уровень 10", a.level >= 10, 6000);
            mile(p, a, "Репутация 50", a.rep >= 50, 8000);
            mile(p, a, "Вкладчик", a.bank >= 50000, 5000);
        }

        public static void kill(LivingEntity e, DamageSource src) {
            if (!(src.getAttacker() instanceof ServerPlayerEntity p) || !(e instanceof Monster)) return;
            Acc a = acc(p.getUuid());
            if (a.contract != null && a.contract.type.equals("KILL")) a.contract.progress++;
            gather(p, a, "hunter", cfg.killBounty + (long) (e.getMaxHealth() / 4), 4);
        }
        public static void breakBlock(PlayerEntity pl, BlockState st) {
            if (!(pl instanceof ServerPlayerEntity p)) return;
            Block b = st.getBlock(); Acc a = acc(p.getUuid());
            if (ORES.contains(b)) {
                if (a.contract != null && a.contract.type.equals("MINE")) a.contract.progress++;
                gather(p, a, "miner", cfg.oreBounty, 3);
            } else if (LOGS.contains(b)) {
                gather(p, a, "lumber", cfg.logBounty, 2);
            } else if (b instanceof CropBlock) {
                CropBlock crop = (CropBlock) b;
                if (crop.getAge(st) >= crop.getMaxAge()) gather(p, a, "farmer", cfg.cropBounty, 2);
            }
        }
        public static ActionResult useBlock(PlayerEntity pl, World w, Hand hand, BlockHitResult hit) {
            BlockState st = w.getBlockState(hit.getBlockPos());
            String s = null;
            if (st.isOf(Content.REGISTER)) s = "market";
            else if (st.isOf(Content.ATM)) s = "bank";
            else if (st.isOf(Content.TERMINAL)) s = "business";
            if (s == null) return ActionResult.PASS;
            if (!w.isClient) {
                if (pl instanceof ServerPlayerEntity sp && ServerPlayNetworking.canSend(sp, OpenGuiPayload.ID))
                    ServerPlayNetworking.send(sp, new OpenGuiPayload(s));
                dirty = true; wantFull = true;
            }
            return ActionResult.SUCCESS;
        }

        private static void updateCaravan(boolean announce) {
            Trader caravan = save.traders.get("caravan");
            if (caravan != null && save.caravanUntil < save.day) {
                if (caravan.entity != null && !caravan.entity.isEmpty() && server != null) {
                    try {
                        Entity npc = server.getOverworld().getEntity(UUID.fromString(caravan.entity));
                        if (npc != null) npc.discard();
                    } catch (Exception ignored) {}
                }
                save.traders.remove("caravan");
                for (Acc account : save.accounts.values()) if ("caravan".equals(account.selectedTrader)) account.selectedTrader = "farmer";
                save.npcOrders.removeIf(o -> "caravan".equals(o.traderId));
                save.marketNews = "Караван покинул поселение";
                caravan = null; saveDirty = true;
            }
            if (caravan == null && server != null && new Random(save.day * 31337L + 17).nextInt(5) == 0) {
                caravan = new Trader("caravan", "Караванщик Сай", "Караван • редкие ресурсы", 32000, 55);
                save.traders.put("caravan", caravan);
                save.caravanUntil = save.day + 2;
                save.marketNews = "Караван прибыл! Редкие ресурсы принимают по повышенной цене";
                spawnTraders(server);
                if (announce) {
                    ServerPlayerEntity player = host();
                    if (player != null) msg(player, "§6Караван прибыл к точке появления! Он пробудет " + (save.caravanUntil-save.day) + " игровых дней.");
                }
                saveDirty = true;
            }
        }

        private static void newDay() {
            if (save.dailyMarketFlow == null) save.dailyMarketFlow = new HashMap<>();
            // Persist each product's new bounded quote at the daily market close.
            for (String id : cfg.prices.keySet()) {
                save.marketQuotes.put(id, Math.max(1L, marketQuote(id)));
            }
            save.dailyMarketFlow.clear();
            save.supply.replaceAll((k, v) -> v * 0.85);
            updateCaravan(true);
            // Торговцы ежедневно восстанавливают часть капитала и спроса.
            for (Trader trader : save.traders.values()) {
                trader.capital = Math.min(80000, trader.capital + 2500 + save.day * 10 + save.worldLevel * 100L);
                trader.stock = Math.min(300, trader.stock + 45 + save.worldLevel);
            }
            refreshNpcOrders();
            Random activity = new Random(save.day * 65537L + 91);
            for (Trader trader : save.traders.values()) {
                List<String> preferred = new ArrayList<>();
                for (String id : cfg.prices.keySet()) if (traderMultiplier(trader.id, id) > 1.05) preferred.add(id);
                if (!preferred.isEmpty()) {
                    String traded = preferred.get(activity.nextInt(preferred.size()));
                    save.supply.merge(traded, 8.0 + activity.nextInt(18), Double::sum);
                }
            }
            if (save.marketNews == null || !save.marketNews.startsWith("Караван")) {
                save.marketNews = "Торговцы обновили заявки и закупили товары на рынке";
            }
            long total = 0; for (Acc a : save.accounts.values()) total += a.wallet + a.bank;
            save.inflation = clamp(total / cfg.moneyBaseline, 0.6, 2.5);

            Random r = new Random(save.day * 7919L);
            save.hot.clear();
            List<String> keys = new ArrayList<>(cfg.prices.keySet());
            for (int i = 0; i < 2 && !keys.isEmpty(); i++) save.hot.add(keys.remove(r.nextInt(keys.size())));
            double drift = 0.012 + (save.event.equals("BOOM") ? 0.05 : save.event.equals("CRISIS") ? -0.06 : 0);
            save.fundNav = clamp(save.fundNav * (1 + drift + r.nextGaussian() * 0.05), 20, 5000);

            ServerPlayerEntity p = host();
            for (Biz b : save.businesses.values()) {
                Acc o = save.accounts.get(b.owner); if (o == null) continue;
                Cfg.Biz t = cfg.business.get(b.type); if (t == null) continue;
                long upkeep = t.upkeep * b.level;
                if (o.bank >= upkeep) o.bank -= upkeep; else b.broken = true;
                if (!b.broken) {
                    long inc = income(b, o);
                    if (b.level >= 5 && p != null && b.owns(p)) { earn(p, inc, "auto"); }
                    else b.pending += inc;
                }
                if (save.day > b.insuredUntil && r.nextDouble() < 0.02) b.broken = true;
            }
            for (Acc a : save.accounts.values()) {
                a.bank += Math.min(50000, Math.round(a.bank * cfg.bankInterest));
                if (p != null && a.rep > 0) earn(p, a.rep * 2L, "rep");
            }
            if (save.day >= save.eventEnd) {
                int k = r.nextInt(6); save.event = k == 0 ? "BOOM" : k == 1 ? "CRISIS" : "NONE";
                save.eventEnd = save.day + 2 + r.nextInt(3);
                if (p != null && !save.event.equals("NONE")) msg(p, "Рынок: §e" + save.event);
            }
            priceDirty = true; dirty = true; saveDirty = true; persist();
        }

        private static void publish() {
            if (server == null) return;
            for (ServerPlayerEntity player : server.getPlayerManager().getPlayerList()) publish(player);
        }
        private static void publish(ServerPlayerEntity p) {
            Acc a = acc(p.getUuid());
            Snap s = new Snap();
            s.wallet = a.wallet; s.bank = a.bank; s.level = a.level; s.xp = a.xp; s.xpNeed = xpNeed(a.level);
            s.worldLevel = save.worldLevel; s.worldXp = save.worldXp; s.worldXpNeed = worldXpNeed();
            s.rep = a.rep; s.day = save.day; s.event = save.event; s.slots = slots(a);
            s.earned = a.earned; s.spent = a.spent; s.canDaily = a.lastDaily != save.day;
            s.contract = contractText(a.contract);
            s.contractReady = a.contract != null && a.contract.progress >= a.contract.need;
            s.marketNews = save.marketNews == null ? "" : save.marketNews;
            s.activeNpcOrder = a.activeNpcOrder == null ? "" : a.activeNpcOrder;
            s.selectedTrader = a.selectedTrader == null ? "farmer" : a.selectedTrader;
            s.job = a.job; s.fundNav = save.fundNav;
            s.fundValue = Math.round(a.fundUnits * save.fundNav); s.fundInvested = a.fundInvested;
            s.walletText = fmt(a.wallet); s.bankText = fmt(a.bank);
            for (int i = 0; i < JOBS.length; i++) if (JOBS[i].equals(a.job)) s.jobName = JOB_NAMES[i];

            int bizCount = 0;
            for (Biz b : save.businesses.values()) if (b.owns(p)) { bizCount++; s.income += income(b, a); }
            s.bizCount = bizCount;
            s.incomeText = fmt(s.income);
            s.hudSub = "Ур. " + a.level + "  •  " + s.incomeText + "/день  •  " + s.jobName;
            milestones(p, a, bizCount);

            if (wantFull) {
                s.hot.addAll(save.hot);
                for (Trader t : save.traders.values()) {
                    TraderRow tr = new TraderRow(); tr.id=t.id; tr.name=t.name; tr.specialty=t.specialty;
                    tr.capital=t.capital; tr.stock=t.stock;
                    tr.daysLeft = t.id.equals("caravan") ? (int)Math.max(0, save.caravanUntil-save.day) : 0;
                    if (a.traderRep == null) a.traderRep = new HashMap<>();
                    tr.reputation = a.traderRep.getOrDefault(t.id, 0);
                    tr.selected = t.id.equals(s.selectedTrader);
                    s.traders.add(tr);
                }
                for (NpcOrder o : save.npcOrders) {
                    OrderRow row = new OrderRow(); row.id=o.id; row.itemId=o.itemId; row.item=itemName(o.itemId);
                    Trader owner=save.traders.get(o.traderId); row.trader=owner == null ? o.traderId : owner.name;
                    row.amount=o.amount; row.delivered=o.delivered; row.reward=o.reward; row.daysLeft=(int)Math.max(0,o.expiresDay-save.day);
                    row.mine=p.getUuidAsString().equals(o.claimedBy); row.claimed=o.claimedBy != null && !o.claimedBy.isEmpty();
                    s.orders.add(row);
                }
                for (String id : cfg.prices.keySet()) {
                    Row r = new Row(); r.id = id; Item it = item(id);
                    r.name = it == null ? id : it.getName().getString();
                    r.sell = price(id); r.buy = buyPrice(id); r.hot = save.hot.contains(id);
                    s.rows.add(r);
                }
                for (Biz b : save.businesses.values()) {
                    if (!b.owns(p)) continue;
                    BizRow r = new BizRow(); r.id = b.id; r.name = cfg.business.get(b.type).name; r.level = b.level;
                    r.pending = b.pending; r.broken = b.broken; r.up = upCost(b); r.fix = fixCost(b);
                    r.ins = insCost(b); r.insured = Math.max(0, b.insuredUntil - save.day);
                    s.biz.add(r);
                }
                for (Map.Entry<String, Cfg.Biz> e : cfg.business.entrySet()) {
                    TypeRow t = new TypeRow(); t.id = e.getKey(); t.name = e.getValue().name;
                    t.cost = e.getValue().cost; t.income = e.getValue().income; s.types.add(t);
                }
                for (int i = 0; i < JOBS.length; i++) {
                    JobRow j = new JobRow(); j.id = JOBS[i]; j.name = JOB_NAMES[i]; j.desc = JOB_DESC[i];
                    j.lvl = jobLvl(a, JOBS[i]); j.xp = a.jobXp.getOrDefault(JOBS[i], 0); j.need = 100 * j.lvl;
                    j.active = JOBS[i].equals(a.job); s.jobs.add(j);
                }
            }
            snap = s; rev++;
            if (ServerPlayNetworking.canSend(p, SnapshotPayload.ID))
                ServerPlayNetworking.send(p, new SnapshotPayload(GSON.toJson(s)));
        }

        public static void handle(ServerPlayerEntity p, String action, String arg, long amount) {
            long amt = Math.max(1, Math.min(amount, 1000000000L));
            int cnt = (int) Math.max(1, Math.min(amount, 2304));
            switch (action) {
                case "sell": sell(p, arg, cnt); break;
                case "trader_sell": { String[] parts=arg.split("\\|",2); if(parts.length==2) traderSell(p,parts[0],parts[1],cnt); break; }
                case "npc_accept": acceptNpcOrder(p, arg); break;
                case "npc_deliver": deliverNpcOrder(p, arg, cnt); break;
                case "npc_abandon": abandonNpcOrder(p); break;
                case "select_trader": {
                    if (save.traders.containsKey(arg)) { acc(p.getUuid()).selectedTrader = arg; saveDirty = true; }
                    else msg(p, "Этот торговец сейчас недоступен.");
                    break;
                }
                case "buy": buy(p, arg, cnt); break;
                case "deposit": deposit(p, amt); break;
                case "withdraw": withdraw(p, amt); break;
                case "cash_in": cashIn(p); break;
                case "cash_out": cashOut(p, amt); break;
                case "daily": daily(p); break;
                case "fund_buy": fundBuy(p, amt); break;
                case "fund_sell": fundSell(p); break;
                case "job": setJob(p, arg); break;
                case "biz_buy": buyBiz(p, arg); break;
                case "biz_up": upgradeBiz(p, arg); break;
                case "biz_fix": repairBiz(p, arg); break;
                case "biz_ins": insureBiz(p, arg); break;
                case "biz_sell": sellBiz(p, arg); break;
                case "collect": collect(p); break;
                case "c_accept": acceptContract(p, (int) Math.max(1, Math.min(3, amount))); break;
                case "c_claim": claimContract(p); break;
                case "c_reroll": rerollContract(p); break;
                default: break;
            }
            dirty = true;
        }
    }

    // ======================= КОМАНДЫ =======================
    public static class Cmd {
        public static void init() {
            CommandRegistrationCallback.EVENT.register((d, access, env) ->
                d.register(CommandManager.literal("econ")
                    .then(CommandManager.literal("gui").executes(c -> {
                        if (c.getSource().getEntity() instanceof ServerPlayerEntity p && ServerPlayNetworking.canSend(p, OpenGuiPayload.ID))
                            ServerPlayNetworking.send(p, new OpenGuiPayload("overview"));
                        Econ.wantFull = true; Econ.dirty = true; return 1;
                    }))
                    .then(CommandManager.literal("balance").executes(c -> {
                        ServerPlayerEntity p = c.getSource().getPlayer(); if (p == null) return 0;
                        Acc a = Econ.acc(p.getUuid());
                        Econ.msg(p, "Кошелёк " + Econ.fmt(a.wallet) + " ₭ | Банк " + Econ.fmt(a.bank)
                                + " ₭ | Ур. " + a.level + " | Профессия " + a.job); return 1; }))
                    .then(CommandManager.literal("job").then(CommandManager.argument("name", StringArgumentType.word())
                        .executes(c -> { ServerPlayerEntity p = c.getSource().getPlayer();
                            if (p != null) Econ.setJob(p, StringArgumentType.getString(c, "name")); return 1; })))
                    .then(CommandManager.literal("daily").executes(c -> {
                        ServerPlayerEntity p = c.getSource().getPlayer(); if (p != null) Econ.daily(p); return 1; }))
                    .then(CommandManager.literal("collect").executes(c -> {
                        ServerPlayerEntity p = c.getSource().getPlayer(); if (p != null) Econ.collect(p); return 1; }))
                    .then(CommandManager.literal("give").requires(s -> s.hasPermissionLevel(2))
                        .then(CommandManager.argument("amount", LongArgumentType.longArg(1)).executes(c -> {
                            ServerPlayerEntity p = c.getSource().getPlayer();
                            if (p != null) Econ.earn(p, LongArgumentType.getLong(c, "amount"), "admin"); return 1; })))));
        }
    }

    // ======================= КЛИЕНТ =======================
    public static class Client implements ClientModInitializer {
        private static int lastRev = -1;
        public static void act(String action, String arg, long amount) {
            if (MinecraftClient.getInstance().player == null) return;
            ClientPlayNetworking.send(new ActionPayload(action, arg == null ? "" : arg, amount));
        }
        @Override public void onInitializeClient() {
            Cfg.load();
            ClientPlayNetworking.registerGlobalReceiver(SnapshotPayload.ID, (payload, context) -> {
                try {
                    Snap received = GSON.fromJson(payload.json(), Snap.class);
                    if (received != null) { Econ.snap = received; Econ.rev++; }
                } catch (Exception e) { LOG.error("snapshot packet", e); }
            });
            ClientPlayNetworking.registerGlobalReceiver(OpenGuiPayload.ID, (payload, context) -> {
                MinecraftClient mc = MinecraftClient.getInstance();
                mc.setScreen(new Gui(payload.tab()));
                Client.act("refresh", "", 1);
            });
            EntityRendererRegistry.register(Content.MERCHANT, MerchantRenderer::new);
            KeyBinding key = KeyBindingHelper.registerKeyBinding(new KeyBinding(
                    "key.econgrowth.open", InputUtil.Type.KEYSYM, GLFW.GLFW_KEY_G, "category.econgrowth"));
            ClientTickEvents.END_CLIENT_TICK.register(mc -> {
                while (key.wasPressed()) { mc.setScreen(new Gui("overview")); Client.act("refresh", "", 1); }
                if (openRequest != null) { String r = openRequest; openRequest = null; Econ.wantFull = true; mc.setScreen(new Gui(r)); }
                if (mc.currentScreen instanceof Gui g && Econ.rev != lastRev) { lastRev = Econ.rev; g.refresh(); }
            });
            HudRenderCallback.EVENT.register((ctx, tick) -> {
                MinecraftClient mc = MinecraftClient.getInstance();
                if (!cfg.hud || mc.player == null || mc.options.hudHidden || mc.currentScreen != null) return;
                Snap s = Econ.snap;
                int w = Math.max(mc.textRenderer.getWidth(s.walletText + " ₭"), mc.textRenderer.getWidth(s.hudSub)) + 12;
                ctx.fill(6, 6, 6 + w, 36, 0x90000000);
                ctx.fill(6, 6, 8, 36, 0xFFE0B341);
                ctx.drawTextWithShadow(mc.textRenderer, s.walletText + " ₭", 13, 11, 0xFFE9C46A);
                ctx.drawTextWithShadow(mc.textRenderer, s.hudSub, 13, 23, 0xFFBFC7D5);
            });
        }
    }

    public static class MerchantRenderer extends MobEntityRenderer<Merchant, PlayerEntityModel<Merchant>> {
        private static final Identifier TEX = Identifier.of(ID, "textures/entity/merchant.png");
        public MerchantRenderer(EntityRendererFactory.Context ctx) {
            super(ctx, new PlayerEntityModel<>(ctx.getPart(EntityModelLayers.PLAYER), false), 0.5f);
        }
        @Override public Identifier getTexture(Merchant e) { return TEX; }
    }

    // ======================= ИНТЕРФЕЙС =======================
    public static class Gui extends Screen {
        private static final String[] TABS = {"overview", "market", "traders", "business", "contracts", "bank", "jobs"};
        private static final String[] NAMES = {"Домой", "Лавка", "Купцы", "Дело", "Заказы", "Банк", "Ремесло"};
        private String tab; private int page = 0; private String amtText = "16";
        private TextFieldWidget amt;
        private TextFieldWidget search;
        private String searchText = "";
        private final List<String> lines = new ArrayList<>();

        public Gui(String tab) { super(Text.literal("Экономика")); this.tab = tab; }
        public void refresh() { boolean keepSearch = search != null && search.isFocused(); if (amt != null) amtText = amt.getText(); if (keepSearch) searchText = search.getText(); clearAndInit(); if (keepSearch && search != null) setFocused(search); }
        @Override public void removed() { super.removed(); Econ.wantFull = false; Econ.dirty = true; }
        private long amount() { try { return Math.max(1, Math.min(Long.parseLong(amt.getText().trim()), 1000000000L)); } catch (Exception e) { return 1; } }
        private ButtonWidget btn(int x, int y, int w, String label, Runnable r) {
            return ButtonWidget.builder(Text.literal(label), b -> r.run()).dimensions(x, y, w, 18).build();
        }
        @Override protected void init() {
            lines.clear(); Econ.wantFull = true; Econ.dirty = true;
            int cx = width / 2, tw = 60, sx = cx - TABS.length * tw / 2;
            for (int i = 0; i < TABS.length; i++) {
                String t = TABS[i];
                addDrawableChild(btn(sx + i * tw, 14, tw - 2, NAMES[i], () -> { tab = t; page = 0; refresh(); }));
            }
            amt = new TextFieldWidget(textRenderer, cx - 190, height - 40, 70, 16, Text.literal("кол-во"));
            amt.setText(amtText); amt.setMaxLength(12); addDrawableChild(amt);
            if (tab.equals("market")) {
                search = new TextFieldWidget(textRenderer, cx - 190, 43, 220, 16, Text.literal("Поиск товара"));
                search.setMaxLength(40); search.setText(searchText);
                search.setChangedListener(v -> { searchText=v; page=0; refresh(); }); addDrawableChild(search);
            }
            addDrawableChild(btn(cx + 120, height - 41, 70, "Закрыть", this::close));

            Snap s = Econ.snap; int y = 74, rh = 22, lx = cx - 190;
            if (tab.equals("market")) {
                List<Row> filtered = new ArrayList<>();
                for (Row row : s.rows) if (row.name.toLowerCase(Locale.ROOT).contains(searchText.toLowerCase(Locale.ROOT)) || row.id.toLowerCase(Locale.ROOT).contains(searchText.toLowerCase(Locale.ROOT))) filtered.add(row);
                int per = 7, from = page * per, to = Math.min(from + per, filtered.size());
                for (int i = from; i < to; i++) {
                    Row r = filtered.get(i); int ry = y + (i - from) * rh;
                    lines.add((r.hot ? "§6★ " : "§f") + r.name + "  §7прод. §a" + String.format("%.1f", r.sell)
                            + "§7 / пок. §c" + String.format("%.1f", r.buy));
                    addDrawableChild(btn(cx + 60, ry - 4, 62, "Продать", () -> Client.act("sell", r.id, amount())));
                    addDrawableChild(btn(cx + 126, ry - 4, 62, "Купить", () -> Client.act("buy", r.id, amount())));
                    addDrawableChild(btn(cx - 8, ry - 4, 64, "Скупщику", () -> Client.act("trader_sell", s.selectedTrader+"|"+r.id, amount())));
                }
                addDrawableChild(btn(lx, height - 66, 70, "← стр.", () -> { page = Math.max(0, page - 1); refresh(); }));
                addDrawableChild(btn(lx + 76, height - 66, 70, "стр. →", () -> { if ((page + 1) * per < filtered.size()) page++; refresh(); }));
            } else if (tab.equals("traders")) {
                lines.add("§6✦ Рынок просыпается каждый игровой день — заглядывай за новинками!");
                lines.add("§7Выбери своего купца: любимые товары он берёт по щедрой цене.");
                lines.add("§cНовости с площади: §f" + s.marketNews);
                int i=0;
                for (TraderRow t : s.traders) {
                    int ry=y+12+i*38;
                    lines.add((t.selected ? "§6▶ " : "§e") + t.name + " §7— "+t.specialty);
                    lines.add("§7Капитал §a"+Econ.fmt(t.capital)+" ₭ §7• спрос §f"+t.stock+" ед. §7• доверие §b"+t.reputation+"/20"
                            + (t.id.equals("caravan") ? " §6• уезжает через "+t.daysLeft+" дн." : ""));
                    addDrawableChild(btn(cx+92,ry+12,96,t.selected ? "Выбран" : "Выбрать",() -> {
                        Client.act("select_trader", t.id, 1); tab="market"; page=0; searchText=""; refresh();
                    }));
                    i++;
                }
                lines.add("§7Торговля повышает доверие: на максимуме бонус к цене достигает 20%.");
            } else if (tab.equals("business")) {
                lines.add("§6Твоя лавка: §f" + s.bizCount + "/" + s.slots + " местечек   §a+" + s.incomeText + " ₭/день");
                int i = 0;
                for (BizRow b : s.biz) {
                    int ry = y + 16 + i * rh;
                    lines.add((b.broken ? "§c[!] " : "§a") + b.name + " §7ур." + b.level + "  выручка §e" + Econ.fmt(b.pending)
                            + (b.insured > 0 ? " §bстрах." + b.insured + "д" : ""));
                    addDrawableChild(btn(cx + 20, ry - 4, 52, "Улучш.", () -> Client.act("biz_up", b.id, 1)));
                    addDrawableChild(btn(cx + 76, ry - 4, 52, b.broken ? "Ремонт" : "Страх.",
                            () -> Client.act(b.broken ? "biz_fix" : "biz_ins", b.id, 1)));
                    addDrawableChild(btn(cx + 132, ry - 4, 52, "Продать", () -> Client.act("biz_sell", b.id, 1)));
                    i++;
                }
                int by = y + 22 + i * rh;
                addDrawableChild(btn(lx, by, 120, "Собрать выручку", () -> Client.act("collect", "", 1)));
                lines.add("§7—— открыть новый (встань на ровном открытом месте) ——");
                int ty = by + 26;
                for (TypeRow t : s.types) {
                    if (ty > height - 80) break;
                    lines.add("§f" + t.name + " §7цена §e" + Econ.fmt(t.cost) + " §7доход §a" + Econ.fmt(t.income) + "/д");
                    addDrawableChild(btn(cx + 100, ty - 4, 88, "Открыть", () -> Client.act("biz_buy", t.id, 1)));
                    ty += rh;
                }
            } else if (tab.equals("contracts")) {
                lines.add("§6Письмо из гильдии: §f" + s.contract);
                addDrawableChild(btn(lx, y + 22, 100, "Лёгкий 1★", () -> Client.act("c_accept", "", 1)));
                addDrawableChild(btn(lx + 110, y + 22, 100, "Средний 2★", () -> Client.act("c_accept", "", 2)));
                addDrawableChild(btn(lx + 220, y + 22, 100, "Тяжёлый 3★", () -> Client.act("c_accept", "", 3)));
                addDrawableChild(btn(lx, y + 48, 120, "Забрать награду", () -> Client.act("c_claim", "", 1)));
                addDrawableChild(btn(lx + 130, y + 48, 140, "Сменить (50 ₭)", () -> Client.act("c_reroll", "", 1)));
                lines.add("§7Выбирай по силам: охота, руда или доставка. За дело — награда!");
                lines.add("§6ЗАКАЗЫ ТОРГОВЦЕВ §7• срок — несколько игровых дней");
                if (!s.activeNpcOrder.isEmpty()) {
                    lines.add("§eАктивный заказ: §f" + s.activeNpcOrder + " §7(сдавай частями)");
                    addDrawableChild(btn(cx + 82, y + 112, 96, "Отменить", () -> Client.act("npc_abandon", "", 1)));
                } else lines.add("§7Выбери свободный заказ ниже. Одновременно доступен один.");
                int oi=0;
                for (OrderRow o : s.orders) {
                    if (oi >= 5) break;
                    int ry = y + 88 + oi * 34;
                    String status = o.mine ? "МОЙ " + o.delivered + "/" + o.amount : o.claimed ? "ЗАНЯТ" : "СВОБОДЕН";
                    lines.add("§e" + o.trader + " §7→ §f" + o.item + " ×" + o.amount + " §7• " + status);
                    lines.add("§7Награда §a" + Econ.fmt(o.reward) + " ₭ §7• осталось " + o.daysLeft + " дн.");
                    if (o.mine) addDrawableChild(btn(cx + 78, ry + 2, 112, "Сдать предметы", () -> Client.act("npc_deliver", o.id, amount())));
                    else if (!o.claimed && s.activeNpcOrder.isEmpty()) addDrawableChild(btn(cx + 78, ry + 2, 112, "Принять", () -> Client.act("npc_accept", o.id, 1)));
                    else addDrawableChild(btn(cx + 78, ry + 2, 112, "Недоступен", () -> {}));
                    oi++;
                }
                if (oi == 0) lines.add("§7Новые заявки появятся в начале игрового дня.");
                lines.add("§aКаждая часть поставки оплачивается сразу. Купцы запомнят твою помощь!");
            } else if (tab.equals("bank")) {
                lines.add("§eКошелёк: §f" + s.walletText + " ₭    §eСчёт: §f" + s.bankText + " ₭");
                addDrawableChild(btn(lx, y + 16, 110, "В банк", () -> Client.act("deposit", "", amount())));
                addDrawableChild(btn(lx + 120, y + 16, 110, "Из банка", () -> Client.act("withdraw", "", amount())));
                addDrawableChild(btn(lx, y + 42, 110, "Внести наличные", () -> Client.act("cash_in", "", 1)));
                addDrawableChild(btn(lx + 120, y + 42, 110, "Обналичить", () -> Client.act("cash_out", "", amount())));
                lines.add("§7—— Инвестфонд ——");
                lines.add("§eКурс пая: §f" + String.format("%.1f", s.fundNav) + "   §eТвои паи: §f" + Econ.fmt(s.fundValue)
                        + " ₭   §7вложено " + Econ.fmt(s.fundInvested));
                addDrawableChild(btn(lx, y + 104, 150, "Купить паи (сумма)", () -> Client.act("fund_buy", "", amount())));
                addDrawableChild(btn(lx + 160, y + 104, 130, "Продать все", () -> Client.act("fund_sell", "", 1)));
                lines.add("§7Курс меняется каждый день: бум +5%, кризис −6%. Комиссия 2%.");
            } else if (tab.equals("jobs")) {
                lines.add("§eАктивна: §f" + s.jobName + "   §7профессия даёт ×2…×4.9 к доходу за её действия");
                int i = 0;
                for (JobRow j : s.jobs) {
                    int ry = y + 20 + i * rh;
                    lines.add((j.active ? "§a▶ " : "§7") + j.name + " §7ур." + j.lvl + " (" + j.xp + "/" + j.need + ") — " + j.desc);
                    addDrawableChild(btn(cx + 110, ry - 4, 78, j.active ? "Активна" : "Выбрать", () -> Client.act("job", j.id, 1)));
                    i++;
                }
                lines.add("§7Уровень профессии растёт от действий. Переключать можно свободно.");
            } else {
                lines.add("§6☕ День " + s.day + "   §eНа площади: §f" + s.event + "   §eТвоё ремесло: §f" + s.jobName);
                lines.add("§eКошелёк: §f" + s.walletText + " ₭   §eБанк: §f" + s.bankText + " ₭");
                lines.add("§eУровень игрока " + s.level + " §7(" + s.xp + "/" + s.xpNeed + ")   §eРепутация: §f" + s.rep);
                lines.add("§6Уровень мирового рынка " + s.worldLevel + " §7(" + Econ.fmt(s.worldXp) + "/" + Econ.fmt(s.worldXpNeed) + " опыта)");
                lines.add("§eБизнесы: §f" + s.bizCount + "/" + s.slots + "   §eДоход: §a" + s.incomeText + " ₭/день");
                lines.add("§eЗаказ: §f" + s.contract);
                lines.add("§c★ Звезда прилавка (×2.5): §f" + (s.hot.isEmpty() ? "пока нет" : String.join(", ", s.hot)));
                lines.add("§7Заработано всего " + Econ.fmt(s.earned) + " ₭   потрачено " + Econ.fmt(s.spent) + " ₭");
                addDrawableChild(btn(lx, y + 132, 160, s.canDaily ? "Ежедневный бонус" : "Бонус получен", () -> Client.act("daily", "", 1)));
            }
        }
        // Поддержка legacy-цветов (§a, §6 и т. д.) в обычных строках.
        private Text styled(String value) {
            net.minecraft.text.MutableText out = Text.empty();
            net.minecraft.text.MutableText part = Text.empty();
            Formatting color = Formatting.WHITE;
            boolean bold = false, italic = false, underline = false, strike = false, obfuscated = false;
            for (int i = 0; i < value.length(); i++) {
                char ch = value.charAt(i);
                if (ch == '§' && i + 1 < value.length()) {
                    if (!part.getString().isEmpty()) out.append(part);
                    part = Text.empty();
                    Formatting f = Formatting.byCode(value.charAt(++i));
                    if (f != null) {
                        if (f.isColor()) { color = f; bold = italic = underline = strike = obfuscated = false; }
                        else if (f == Formatting.BOLD) bold = true;
                        else if (f == Formatting.ITALIC) italic = true;
                        else if (f == Formatting.UNDERLINE) underline = true;
                        else if (f == Formatting.STRIKETHROUGH) strike = true;
                        else if (f == Formatting.OBFUSCATED) obfuscated = true;
                        else if (f == Formatting.RESET) { color = Formatting.WHITE; bold = italic = underline = strike = obfuscated = false; }
                    }
                    continue;
                }
                part.append(Text.literal(String.valueOf(ch)).formatted(color));
                if (bold) part.styled(s -> s.withBold(true));
                if (italic) part.styled(s -> s.withItalic(true));
                if (underline) part.styled(s -> s.withUnderline(true));
                if (strike) part.styled(s -> s.withStrikethrough(true));
                if (obfuscated) part.styled(s -> s.withObfuscated(true));
            }
            if (!part.getString().isEmpty()) out.append(part);
            return out;
        }
        // Девятисегментная отрисовка: углы рамки не растягиваются.
        private void drawPanel(DrawContext ctx, int x, int y, int w, int h) {
            Identifier tex = Identifier.of(ID, "textures/gui/panel.png");
            int b = 8, mid = 64 - b * 2;
            int[] dx = {x, x + b, x + w - b};
            int[] dy = {y, y + b, y + h - b};
            int[] dw = {b, w - b * 2, b};
            int[] dh = {b, h - b * 2, b};
            int[] uv = {0, b, 64 - b};
            int[] us = {b, mid, b};
            for (int row = 0; row < 3; row++) {
                for (int col = 0; col < 3; col++) {
                    ctx.drawTexture(tex, dx[col], dy[row], dw[col], dh[row],
                            (float) uv[col], (float) uv[row], us[col], us[row], 64, 64);
                }
            }
        }
        @Override public void render(DrawContext ctx, int mx, int my, float delta) {
            renderBackground(ctx, mx, my, delta);
            int cx = width / 2;
            int panelW = Math.min(440, width - 24);
            int left = cx - panelW / 2;
            int top = 38;
            int bottom = height - 48;

            // Сначала фон панели, затем элементы управления, а текст — последним слоем.
            // Это гарантирует, что надписи не окажутся под фоном/виджетами.
            drawPanel(ctx, left, top, panelW, bottom - top);
            ctx.fill(left + 8, top + 8, left + panelW - 8, top + 43, 0xD51B3D30);
            ctx.fill(left + 12, top + 43, left + panelW - 12, top + 45, 0xFFD8A64B);
            ctx.fill(left + 14, top + 11, left + 16, top + 39, 0xFFE5B85B);
            ctx.fill(left + panelW - 16, top + 11, left + panelW - 14, top + 39, 0xFFE5B85B);
            super.render(ctx, mx, my, delta);

            ctx.drawCenteredTextWithShadow(textRenderer, Text.literal("❄ ЗИМНИЙ РЫНОК ❄").formatted(Formatting.YELLOW, Formatting.BOLD), cx, 7, 0xFFFFFF);
            String subtitle = tab.equals("contracts") ? "Почта торговцев • свежие поручения" : tab.equals("traders") ? "Знакомься с купцами, ищи выгодные сделки" : tab.equals("market") ? "Что сегодня в цене? Загляни на прилавки!" : "Горячий чай, тёплые сделки и немного снега";
            ctx.drawCenteredTextWithShadow(textRenderer, Text.literal(subtitle).formatted(Formatting.WHITE), cx, 22, 0xFFFFFF);

            int y = 74;
            for (int i = 0; i < lines.size(); i++) {
                String line = lines.get(i);
                int rowY = y + i * 22;
                if (rowY + 13 > bottom - 8) break;
                 int fill = i == 0 ? 0x665D8A59 : (i % 2 == 0 ? 0x3DDBB66A : 0x30202F27);
                ctx.fill(left + 12, rowY - 4, left + panelW - 12, rowY + 16, fill);
                if (i == 0) ctx.fill(left + 12, rowY - 4, left + 15, rowY + 16, 0xFFE2B45D);
                ctx.drawTextWithShadow(textRenderer, styled(line), left + 20, rowY, 0xFFFFEED0);
            }
            ctx.drawTextWithShadow(textRenderer, styled("§6✦ §7Количество / сумма  §6✦"), left + 16, height - 54, 0xFFFFD98A);
        }
        @Override public boolean shouldPause() { return false; }
    }
}
'''



def domain_sources():
    """Generate isolated, deterministic domain services for EconGrowth 2.0."""
    base = 'src/main/java/com/econgrowth/common/'
    w(base + 'economy/Money.java', r'''package com.econgrowth.common.economy;

/** Currency is stored as integer minor units; floating point is presentation-only. */
public record Money(long units) {
    public Money {
        if (units < 0) throw new IllegalArgumentException("Money cannot be negative");
    }
    public Money plus(Money other) {
        return new Money(Math.addExact(units, other.units));
    }
    public Money minus(Money other) {
        if (other.units > units) throw new IllegalArgumentException("Insufficient funds");
        return new Money(units - other.units);
    }
}
''')
    w(base + 'market/MarketPriceEngine.java', r'''package com.econgrowth.common.market;

/**
 * Deterministic bounded price model. It has no Minecraft/client dependencies,
 * so it can be unit-tested and later shared by the market UI and NPC simulation.
 */
public final class MarketPriceEngine {
    private MarketPriceEngine() {}

    public static long nextPrice(long basePrice, long previousPrice, long stock,
                                 long targetStock, long netDemand, long marketDepth,
                                 long minPrice, long maxPrice) {
        if (basePrice <= 0 || previousPrice <= 0 || minPrice <= 0
                || maxPrice < minPrice || marketDepth <= 0) {
            throw new IllegalArgumentException("Invalid market price parameters");
        }
        if (targetStock < 0 || stock < 0) throw new IllegalArgumentException("Negative stock");
        double scarcity = targetStock == 0 ? 0.0
                : clamp(((double) targetStock - stock) / targetStock, -1.0, 1.0);
        double flow = clamp((double) netDemand / marketDepth, -1.0, 1.0);
        // Balanced mode: scarcity has a visible effect, while trade flow is gentler.
        double pressure = clamp(scarcity * 0.28 + flow * 0.16, -0.40, 0.40);
        double target = basePrice * Math.exp(pressure);
        // Smooth the response and limit one update to +/- 8% to avoid price shocks.
        double smoothed = previousPrice * 0.65 + target * 0.35;
        double lower = previousPrice * 0.92;
        double upper = previousPrice * 1.08;
        long result = Math.round(clamp(smoothed, lower, upper));
        return Math.max(minPrice, Math.min(maxPrice, result));
    }

    private static double clamp(double value, double min, double max) {
        return Math.max(min, Math.min(max, value));
    }
}
''')
    w(base + 'economy/AccountBook.java', r'''package com.econgrowth.common.economy;

import java.util.*;

/** Immutable account ledger. Transfers either debit and credit together or do nothing. */
public final class AccountBook {
    public record Entry(String id, String from, String to, long amount, String reason) {
        public Entry {
            if (id == null || id.isBlank() || from == null || to == null || reason == null
                    || amount <= 0 || from.equals(to))
                throw new IllegalArgumentException("Invalid ledger entry");
        }
    }
    private final Map<String, Money> balances;
    private final List<Entry> journal;

    public AccountBook(Map<String, Money> openingBalances) {
        Map<String, Money> copy = new LinkedHashMap<>();
        openingBalances.forEach((id, money) -> {
            if (id == null || id.isBlank() || money == null) throw new IllegalArgumentException("Invalid account");
            copy.put(id, money);
        });
        balances = Collections.unmodifiableMap(copy);
        journal = List.of();
    }
    private AccountBook(Map<String, Money> balances, List<Entry> journal) {
        this.balances = Collections.unmodifiableMap(new LinkedHashMap<>(balances));
        this.journal = List.copyOf(journal);
    }
    public Money balance(String account) {
        Money value = balances.get(account);
        if (value == null) throw new IllegalArgumentException("Unknown account: " + account);
        return value;
    }
    public List<Entry> journal() { return journal; }
    public AccountBook transfer(String id, String from, String to, long amount, String reason) {
        if (journal.stream().anyMatch(e -> e.id().equals(id)))
            throw new IllegalArgumentException("Duplicate transaction id");
        Entry entry = new Entry(id, from, to, amount, reason);
        Money source = balance(from);
        Money destination = balance(to);
        Money nextSource = source.minus(new Money(amount));
        Money nextDestination = destination.plus(new Money(amount));
        Map<String, Money> next = new LinkedHashMap<>(balances);
        next.put(from, nextSource);
        next.put(to, nextDestination);
        List<Entry> history = new ArrayList<>(journal);
        history.add(entry);
        return new AccountBook(next, history);
    }
}
''')
    w(base + 'economy/Escrow.java', r'''package com.econgrowth.common.economy;

import java.util.*;

/** Order escrow: reserve once, settle once, refund unspent funds on cancellation/expiry. */
public final class Escrow {
    public enum State { OPEN, SETTLED, REFUNDED }
    private final String id;
    private final long reserved;
    private final long spent;
    private final State state;

    public Escrow(String id, long reserved) {
        if (id == null || id.isBlank() || reserved <= 0) throw new IllegalArgumentException("Invalid escrow");
        this.id = id; this.reserved = reserved; this.spent = 0; this.state = State.OPEN;
    }
    private Escrow(String id, long reserved, long spent, State state) {
        this.id=id; this.reserved=reserved; this.spent=spent; this.state=state;
    }
    public String id() { return id; }
    public long reserved() { return reserved; }
    public long spent() { return spent; }
    public long refundable() { return reserved - spent; }
    public State state() { return state; }
    public Escrow spend(long amount) {
        requireOpen();
        if (amount <= 0 || amount > refundable()) throw new IllegalArgumentException("Invalid escrow spend");
        return new Escrow(id, reserved, Math.addExact(spent, amount), State.OPEN);
    }
    public Escrow settle() {
        requireOpen();
        return new Escrow(id, reserved, spent, State.SETTLED);
    }
    public Escrow refund() {
        requireOpen();
        return new Escrow(id, reserved, spent, State.REFUNDED);
    }
    private void requireOpen() {
        if (state != State.OPEN) throw new IllegalStateException("Escrow is already closed");
    }
}
''')
    w(base + 'market/MarketItem.java', r'''package com.econgrowth.common.market;

/** Immutable product definition and current market quote. */
public record MarketItem(String id, String category, long basePrice, long price,
                         long stock, long targetStock, long minPrice, long maxPrice,
                         long dailyNetDemand) {
    public MarketItem {
        if (id == null || id.isBlank() || category == null || category.isBlank())
            throw new IllegalArgumentException("Missing product identity");
        if (basePrice <= 0 || price <= 0 || stock < 0 || targetStock < 0
                || minPrice <= 0 || maxPrice < minPrice || price < minPrice || price > maxPrice)
            throw new IllegalArgumentException("Invalid product market values");
    }
    public MarketItem trade(long stockDelta) {
        long nextStock = Math.addExact(stock, stockDelta);
        if (nextStock < 0) throw new IllegalArgumentException("Insufficient market stock");
        long nextDemand = Math.subtractExact(dailyNetDemand, stockDelta);
        return new MarketItem(id, category, basePrice, price, nextStock, targetStock,
                minPrice, maxPrice, nextDemand);
    }
    public MarketItem reprice(long marketDepth) {
        long next = MarketPriceEngine.nextPrice(basePrice, price, stock, targetStock,
                dailyNetDemand, marketDepth, minPrice, maxPrice);
        return new MarketItem(id, category, basePrice, next, stock, targetStock,
                minPrice, maxPrice, 0);
    }
}
''')
    w(base + 'market/MarketBook.java', r'''package com.econgrowth.common.market;

import java.util.*;

/** Immutable market state; callers replace the book only after a validated trade. */
public final class MarketBook {
    private final Map<String, MarketItem> items;

    public MarketBook(Collection<MarketItem> definitions) {
        Map<String, MarketItem> copy = new LinkedHashMap<>();
        for (MarketItem item : definitions) {
            if (copy.putIfAbsent(item.id(), item) != null)
                throw new IllegalArgumentException("Duplicate market item: " + item.id());
        }
        items = Collections.unmodifiableMap(copy);
    }
    private MarketBook(Map<String, MarketItem> items, boolean trusted) {
        this.items = Collections.unmodifiableMap(new LinkedHashMap<>(items));
    }
    public Optional<MarketItem> find(String id) { return Optional.ofNullable(items.get(id)); }
    public Collection<MarketItem> all() { return items.values(); }
    public List<MarketItem> category(String category) {
        return items.values().stream().filter(i -> i.category().equals(category))
                .sorted(Comparator.comparing(MarketItem::id)).toList();
    }
    public MarketBook applyTrade(String id, long stockDelta) {
        MarketItem item = items.get(id);
        if (item == null) throw new IllegalArgumentException("Unknown market item: " + id);
        Map<String, MarketItem> next = new LinkedHashMap<>(items);
        next.put(id, item.trade(stockDelta));
        return new MarketBook(next, true);
    }
    public MarketBook closeTradingDay(long marketDepth) {
        Map<String, MarketItem> next = new LinkedHashMap<>();
        items.forEach((id, item) -> next.put(id, item.reprice(marketDepth)));
        return new MarketBook(next, true);
    }
}
''')
    w(base + 'npc/NpcRoutine.java', r'''package com.econgrowth.common.npc;

/** Time-of-day intent resolver. Movement is performed by the Minecraft adapter. */
public final class NpcRoutine {
    public enum Activity { SLEEP, PREPARE, WORK, SHOP, SOCIAL, REST, RETURN_HOME }
    private NpcRoutine() {}

    public static Activity at(int dayTime, boolean hasWorkplace, boolean isTrader) {
        int hour = Math.floorMod(dayTime / 1000, 24);
        if (hour < 6 || hour >= 22) return Activity.SLEEP;
        if (hour < 8) return Activity.PREPARE;
        if (hour < 12) return hasWorkplace ? Activity.WORK : Activity.SOCIAL;
        if (hour < 14) return Activity.SHOP;
        if (hour < 18) return hasWorkplace ? Activity.WORK : Activity.REST;
        if (hour < 21) return isTrader ? Activity.WORK : Activity.SOCIAL;
        return Activity.RETURN_HOME;
    }
}
''')
    w(base + 'economy/TransactionResult.java', r'''package com.econgrowth.common.economy;

/** Pure validation result used before an atomic balance/inventory mutation. */
public record TransactionResult(boolean accepted, String reason, Money balanceAfter) {
    public static TransactionResult debit(Money balance, Money amount) {
        if (amount == null || balance == null) return new TransactionResult(false, "invalid", balance);
        if (amount.units() == 0) return new TransactionResult(false, "zero_amount", balance);
        if (amount.units() > balance.units()) return new TransactionResult(false, "insufficient_funds", balance);
        return new TransactionResult(true, "ok", new Money(balance.units() - amount.units()));
    }
}
''')
    w('src/test/java/com/econgrowth/common/market/MarketPriceEngineTest.java', r'''package com.econgrowth.common.market;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MarketPriceEngineTest {
    @Test void shortageRaisesPrice() {
        long next = MarketPriceEngine.nextPrice(100, 100, 0, 100, 0, 500, 10, 1000);
        assertTrue(next > 100);
    }
    @Test void surplusLowersPrice() {
        long next = MarketPriceEngine.nextPrice(100, 100, 300, 100, 0, 500, 10, 1000);
        assertTrue(next < 100);
    }
    @Test void dailyMovementIsBounded() {
        long next = MarketPriceEngine.nextPrice(10000, 100, 0, 1000, 10000, 100, 1, 100000);
        assertTrue(next <= 108);
        assertTrue(next >= 92);
    }
    @Test void hardBoundsAreRespected() {
        long next = MarketPriceEngine.nextPrice(10000, 100, 0, 1000, 10000, 100, 95, 105);
        assertTrue(next >= 95 && next <= 105);
    }
    @Test void invalidParametersFailFast() {
        assertThrows(IllegalArgumentException.class,
                () -> MarketPriceEngine.nextPrice(0, 100, 0, 10, 0, 10, 1, 1000));
    }
}
''')
    w('src/test/java/com/econgrowth/common/economy/AccountBookTest.java', r'''package com.econgrowth.common.economy;

import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class AccountBookTest {
    private AccountBook opening() {
        return new AccountBook(Map.of("player", new Money(100), "market", new Money(500)));
    }
    @Test void transferIsAtomicAndAudited() {
        AccountBook next = opening().transfer("tx-1", "player", "market", 40, "market purchase");
        assertEquals(60, next.balance("player").units());
        assertEquals(540, next.balance("market").units());
        assertEquals(1, next.journal().size());
    }
    @Test void failedTransferLeavesOriginalUntouched() {
        AccountBook original = opening();
        assertThrows(IllegalArgumentException.class,
                () -> original.transfer("tx-2", "player", "market", 101, "purchase"));
        assertEquals(100, original.balance("player").units());
        assertTrue(original.journal().isEmpty());
    }
    @Test void duplicateTransactionCannotBeReplayed() {
        AccountBook once = opening().transfer("tx-3", "player", "market", 10, "purchase");
        assertThrows(IllegalArgumentException.class,
                () -> once.transfer("tx-3", "player", "market", 10, "replay"));
    }
}
''')
    w('src/test/java/com/econgrowth/common/economy/EscrowTest.java', r'''package com.econgrowth.common.economy;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EscrowTest {
    @Test void partialSpendLeavesCorrectRefund() {
        Escrow escrow = new Escrow("order-1", 100).spend(35);
        assertEquals(65, escrow.refundable());
        assertEquals(Escrow.State.REFUNDED, escrow.refund().state());
    }
    @Test void cannotOverspend() {
        assertThrows(IllegalArgumentException.class, () -> new Escrow("order-2", 50).spend(51));
    }
    @Test void closedEscrowCannotBeReused() {
        Escrow closed = new Escrow("order-3", 50).settle();
        assertThrows(IllegalStateException.class, closed::refund);
    }
}
''')
    w('src/test/java/com/econgrowth/common/market/MarketBookTest.java', r'''package com.econgrowth.common.market;

import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class MarketBookTest {
    private MarketItem wheat() {
        return new MarketItem("minecraft:wheat", "farm", 10, 10, 20, 100, 2, 80, 0);
    }
    @Test void tradeReturnsNewBookAndTracksStockAndDemand() {
        MarketBook original = new MarketBook(List.of(wheat()));
        MarketBook next = original.applyTrade("minecraft:wheat", -5);
        assertEquals(20, original.find("minecraft:wheat").orElseThrow().stock());
        assertEquals(15, next.find("minecraft:wheat").orElseThrow().stock());
        assertEquals(5, next.find("minecraft:wheat").orElseThrow().dailyNetDemand());
    }
    @Test void cannotSellMoreThanStock() {
        MarketBook book = new MarketBook(List.of(wheat()));
        assertThrows(IllegalArgumentException.class, () -> book.applyTrade("minecraft:wheat", -21));
    }
    @Test void dayCloseResetsFlowAndChangesQuote() {
        MarketBook book = new MarketBook(List.of(wheat())).applyTrade("minecraft:wheat", -20);
        MarketItem next = book.closeTradingDay(100).find("minecraft:wheat").orElseThrow();
        assertTrue(next.price() > 10);
        assertEquals(0, next.dailyNetDemand());
    }
    @Test void duplicateProductsAreRejected() {
        assertThrows(IllegalArgumentException.class, () -> new MarketBook(List.of(wheat(), wheat())));
    }
}
''')
    w('src/test/java/com/econgrowth/common/npc/NpcRoutineTest.java', r'''package com.econgrowth.common.npc;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class NpcRoutineTest {
    @Test void nightIsSleep() { assertEquals(NpcRoutine.Activity.SLEEP, NpcRoutine.at(23000, true, true)); }
    @Test void workingHoursHaveWorkIntent() { assertEquals(NpcRoutine.Activity.WORK, NpcRoutine.at(9000, true, false)); }
    @Test void lunchIsShopping() { assertEquals(NpcRoutine.Activity.SHOP, NpcRoutine.at(13000, true, false)); }
    @Test void eveningTradersKeepTheirStallsOpen() { assertEquals(NpcRoutine.Activity.WORK, NpcRoutine.at(19000, true, true)); }
    @Test void homeboundHourIsExplicit() { assertEquals(NpcRoutine.Activity.RETURN_HOME, NpcRoutine.at(21000, true, false)); }
}
''')
    w('src/test/java/com/econgrowth/common/economy/MoneyTest.java', r'''package com.econgrowth.common.economy;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    @Test void arithmeticIsExact() {
        assertEquals(150, new Money(100).plus(new Money(50)).units());
        assertEquals(50, new Money(100).minus(new Money(50)).units());
    }
    @Test void cannotOverdraw() {
        assertThrows(IllegalArgumentException.class, () -> new Money(10).minus(new Money(11)));
    }
    @Test void overflowIsRejected() {
        assertThrows(ArithmeticException.class, () -> new Money(Long.MAX_VALUE).plus(new Money(1)));
    }
}
''')


if __name__ == '__main__':
    print('Проект:', ROOT)
    build_files(); resources(); textures(); domain_sources()
    w('src/main/java/com/econgrowth/EconMod.java', JAVA)
    print('Файлы созданы, текстуры сгенерированы, код исправлен.')
    if NO_BUILD: print('Сборка пропущена. Зайди в папку: gradle build')
    else: build()
