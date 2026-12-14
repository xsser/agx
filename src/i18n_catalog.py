#!/usr/bin/env python3
"""Extracted multi-language UI string and template catalog for agx (`en`, `zh-CN`, `zh-TW`, `ja`, `ko`, `es`, `fr`, `de`)."""

from __future__ import annotations

import re

_S2T_SRC = '万与丑专业丛东丝丢两严丧个丰临为丽举么义乌乐乔习乡书买乱争于亏云亘亚产亩亲亵亸亿仅仆从仑仓仪们价众优会伛伞伟传伣伤伥伦伧伪伫体佣佥侠侣侥侦侧侨侩侪侬俣俦俨俩俪俫俭债倾偬偻偾偿傥傧储傩儿兑兖党兰关兴兹养兽冁内冈册写军农冯冲决况冻净凄准凉减凑凛几凤凫凭凯击凿刍划刘则刚创删别刬刭刹刽刿剀剂剐剑剥剧劝办务劢动励劲劳势勋勚匀匦匮区医华协单卖占卢卤卧卫却厂厅历厉压厌厍厐厕厘厢厣厦厨厩厮县叁参叆叇双发变叙叠台叶号叹叽后吓吕吗吣吨听启吴呐呒呓呕呖呗员呙呛呜咏咙咛咝咤响哑哒哓哔哕哗哙哜哝哟唛唝唠唡唢唤啧啬啭啮啰啴啸喂喷喽喾嗫嗳嘘嘤嘱噜嚣团园囱围囵国图圆圣圹场坂坏块坚坛坜坝坞坟坠垄垅垆垒垦垩垫垭垯垱垲垴埘埙埚埯堑堕塆墙壮声壳壶壸处备复够头夸夹夺奁奂奋奖奥妆妇妈妩妪妫姗姹娄娅娆娇娈娱娲娴婳婴婵婶媪媭嫒嫔嫱嬷孙学孪宁宝实宠审宪宫宽宾寝对寻导寿将尔尘尝尧尴尸尽层屃屉届属屡屦屿岁岂岖岗岘岙岚岛岭岽岿峃峄峡峣峤峥峦崂崃崄崭嵘嵚嵝巅巩巯币帅师帏帐帘帜带帧帮帱帻帼幂并广庄庆庐庑库应庙庞废庼廪开异弃弑张弥弪弯弹强归当录彟彦彷彻征径徕忆忏志忧忾怀态怂怃怄怅怆怜总怼怿恋恒恳恶恸恹恺恻恼恽悦悫悬悭悮悯惊惧惨惩惫惬惭惮惯愠愤愦愿慑慭懑懒懔戆戋戏戗战戬戯户扑托执扩扪扫扬扰抚抛抟抠抡抢护报担拟拢拣拥拦拧拨择挂挚挛挜挝挞挟挠挡挢挣挤挥挦挽捝捞损捡换捣据掳掴掷掸掺掼揽揾揿搀搁搂搅携摄摅摆摇摈摊撄撑撵撷撸撺擞攒敌敛敩数斋斓斗斩断无旧时旷旸昙昵昼昽显晋晒晓晔晕晖暂暧术朴机杀杂权杆杠条来杨杩杰极构枞枢枣枥枧枨枪枫枭柜柠柽栀栅标栈栉栊栋栌栎栏树栖样栾桠桡桢档桤桥桦桧桨桩梦梼梾梿检棁棂棱椁椟椠椤椭楼榄榅榇榈榉槚槛槟槠横樯樱橥橱橹橼檩欢欤欧歼殁殇残殒殓殚殡殴毁毂毕毙毡毵氇气氢氩氲汇汉汤汹沉沟没沣沤沥沦沧沨沩沪泄泞泪泶泷泸泺泻泼泽泾洁洒洼浃浅浆浇浈浉浊测浍济浏浐浑浒浓浔浕涂涌涛涝涞涟涠涡涢涣涤润涧涨涩淀渊渌渍渎渐渑渔渖渗温湾湿溁溃溅溆溇滗滚滞滟滠满滢滤滥滦滨滩滪漓漤潆潇潋潍潜潴澛澜濑濒灏灭灯灵灾灿炀炉炖炜炝点炼炽烁烂烃烛烟烦烧烨烩烫烬热焕焖焘煴爱爷牍牦牵牺犊状犷犸犹狈狝狞独狭狮狯狰狱狲猃猎猕猡猪猫猬献獭玑玙玚玛玮环现玱玺珐珑珰珲琎琏琐琼瑶瑷璎瓒瓮瓯电画畅畴疖疗疟疠疡疬疭疮疯疱疴痈痉痒痖痨痪痫瘅瘆瘗瘘瘪瘫瘾瘿癞癣癫皑皱皲盏盐监盖盗盘眍眦眬着睁睐睑睾瞆瞒瞩矫矶矾矿砀码砖砗砚砜砺砻砾础硁硕硖硗硙硚确硷碍碛碜碱礴礼祃祎祢祯祷祸禀禄禅离秃秆种积称秽秾稆税稣稳穑穷窃窍窎窑窜窝窥窦窭竖竞笃笋笔笕笺笼笾筑筚筛筜筝筹筼签简箓箦箧箨箩箪箫篑篓篮篯篱簖籁籴类籼粘粜粝粤粪粮糁糇紧絷纟纠纡红纣纤纥约级纨纩纪纫纬纭纮纯纰纱纲纳纴纵纶纷纸纹纺纻纼纽纾线绀绁绂练组绅细织终绉绊绋绌绍绎经绐绑绒结绔绕绖绗绘给绚绛络绝绞统绠绡绢绣绤绥绦继绨绩绪绫绬续绮绯绰绱绲绳维绵绶绷绸绹绺绻综绽绾绿缀缁缂缃缄缅缆缇缈缉缊缋缌缍缎缏缐缑缒缓缔缕编缗缘缙缚缛缜缝缞缟缠缡缢缣缤缥缦缧缨缩缪缫缬缭缮缯缰缱缲缳缴缵罂网罗罚罢罴羁羟羡翘翙翚耢耧耸耻聂聋职聍联聩聪肃肠肤肮肾肿胀胁胆胜胧胨胪胫胶脉脍脏脐脑脓脔脚脱脶脸腊腌腘腭腻腽腾膑膻臜舆舍舣舰舱舻艰艳艺节芈芗芜芦苁苇苈苋苌苍苎苏苧苹范茎茏茑茔茕茧荆荐荙荚荛荜荞荟荠荡荣荤荥荦荧荨荩荪荫荬荭荮药莅莱莲莳莴莶获莸莹莺莼萚萝萤营萦萧萨葱蒇蒉蒋蒌蓝蓟蓠蓣蓥蓦蔂蔷蔹蔺蔼蕰蕲蕴薮藓蘖虏虑虚虫虬虮虱虽虾虿蚀蚁蚂蚕蚝蚬蛊蛎蛏蛮蛰蛱蛲蛳蛴蜕蜗蜡蝇蝈蝉蝎蝼蝾螀螨蟏衅衔补衬衮袄袅袆袜袭袯装裆裈裢裣裤裥褛褴襕见观觃规觅视觇览觉觊觋觌觍觎觏觐觑觞触觯訚詟誉誊讠计订讣认讥讦讧讨让讪讫讬训议讯记讱讲讳讴讵讶讷许讹论讻讼讽设访诀证诂诃评诅识诇诈诉诊诋诌词诎诏诐译诒诓诔试诖诗诘诙诚诛诜话诞诟诠诡询诣诤该详诧诨诩诪诫诬语诮误诰诱诲诳说诵诶请诸诹诺读诼诽课诿谀谁谂调谄谅谆谇谈谊谋谌谍谎谏谐谑谒谓谔谕谖谗谘谙谚谛谜谝谞谟谠谡谢谣谤谥谦谧谨谩谪谫谬谭谮谯谰谱谲谳谴谵谶豮贝贞负贠贡财责贤败账货质贩贪贫贬购贮贯贰贱贲贳贴贵贶贷贸费贺贻贼贽贾贿赀赁赂赃资赅赆赇赈赉赊赋赌赍赎赏赐赑赒赓赔赕赖赗赘赙赚赛赜赝赞赟赠赡赢赣赪赵赶趋趱趸跃跄跞践跶跷跸跹跻踊踌踪踬踯蹑蹒蹰蹿躏躜躯车轧轨轩轪轫转轭轮软轰轱轲轳轴轵轶轷轸轹轺轻轼载轾轿辀辁辂较辄辅辆辇辈辉辊辋辌辍辎辏辐辑辒输辔辕辖辗辘辙辚辞辩辫边辽达迁过迈运还这进远违连迟迩迳迹适选逊递逦逻遗遥邓邝邬邮邹邺邻郏郐郑郓郦郧郸酂酝酦酱酽酾酿采释里鉴銮錾钅钆钇针钉钊钋钌钍钎钏钐钑钒钓钔钕钖钗钘钙钚钛钜钝钞钟钠钡钢钣钤钥钦钧钨钩钪钫钬钭钮钯钰钱钲钳钴钵钶钷钸钹钺钻钼钽钾钿铀铁铂铃铄铅铆铇铈铉铊铋铌铍铎铏铐铑铒铓铔铕铖铗铘铙铚铛铜铝铞铟铠铡铢铣铤铥铦铧铨铩铪铫铬铭铮铯铰铱铲铳铴铵银铷铸铹铺铻铼铽链铿销锁锂锃锄锅锆锇锈锉锊锋锌锍锎锏锐锑锒锓锔锕锖锗锘错锚锛锜锝锞锟锠锡锢锣锤锥锦锧锨锩锪锫锬锭键锯锰锱锲锳锴锵锶锷锸锹锺锻锼锽锾锿镀镁镂镃镄镅镆镇镈镉镊镋镌镍镎镏镐镑镒镓镔镕镖镗镘镙镚镛镜镝镞镟镠镡镢镣镤镥镦镧镨镩镪镫镬镭镮镯镰镱镲镳镴镵镶长门闩闪闫闬闭问闯闰闱闲闳间闵闶闷闸闹闺闻闼闽闾闿阀阁阂阃阄阅阆阇阈阉阊阋阌阍阎阏阐阑阒阓阔阕阖阗阘阙阚阛队阳阴阵阶际陆陇陈陉陕陧陨险随隐隶隽难雏雠雳雾霁霡霭靓静靥鞑鞒鞯韦韧韨韩韪韫韬韵页顶顷顸项顺须顼顽顾顿颀颁颂颃预颅领颇颈颉颊颋颌颍颎颏颐频颒颓颔颕颖颗题颙颚颛颜额颞颟颠颡颢颤颥颦颧风飏飐飑飒飓飔飕飖飗飘飙飚飞飨餍饣饤饥饦饧饨饩饪饫饬饭饮饯饰饱饲饳饴饵饶饷饸饹饺饻饼饽饾饿馀馁馂馃馄馅馆馇馈馉馊馋馌馍馎馏馐馑馒馓馔馕马驭驮驯驰驱驲驳驴驵驶驷驸驹驺驻驼驽驾驿骀骁骂骃骄骅骆骇骈骉骊骋验骍骎骏骐骑骒骓骔骕骖骗骘骙骚骛骜骝骞骟骠骡骢骣骤骥骦骧髅髋髌鬓鬶魇魉鱼鱽鱾鱿鲀鲁鲂鲃鲄鲅鲆鲇鲈鲉鲊鲋鲌鲍鲎鲏鲐鲑鲒鲓鲔鲕鲖鲗鲘鲙鲚鲛鲜鲝鲞鲟鲠鲡鲢鲣鲤鲥鲦鲧鲨鲩鲪鲫鲬鲭鲮鲯鲰鲱鲲鲳鲴鲵鲶鲷鲸鲹鲺鲻鲼鲽鲾鲿鳀鳁鳂鳃鳄鳅鳆鳇鳈鳉鳊鳋鳌鳍鳎鳏鳐鳑鳒鳓鳔鳕鳖鳗鳘鳙鳚鳛鳜鳝鳞鳟鳠鳡鳢鳣鳤鸟鸠鸡鸢鸣鸤鸥鸦鸧鸨鸩鸪鸫鸬鸭鸮鸯鸰鸱鸲鸳鸴鸵鸶鸷鸸鸹鸺鸻鸼鸽鸾鸿鹀鹁鹂鹃鹄鹅鹆鹇鹈鹉鹊鹋鹌鹍鹎鹏鹐鹑鹒鹓鹔鹕鹖鹗鹘鹙鹚鹛鹜鹝鹞鹟鹠鹡鹢鹣鹤鹥鹦鹧鹨鹩鹪鹫鹬鹭鹮鹯鹰鹱鹲鹳鹴鹾麦麸麹黄黉黡黩黪黾鼋鼍鼗鼹齐齑齿龀龁龂龃龄龅龆龇龈龉龊龋龌龙龚龛龟鿎鿏鿔鿭'
_S2T_DST = '萬與醜專業叢東絲丟兩嚴喪個豐臨為麗舉麼義烏樂喬習鄉書買亂爭於虧雲亙亞產畝親褻嚲億僅僕從侖倉儀們價眾優會傴傘偉傳俔傷倀倫傖偽佇體傭僉俠侶僥偵側僑儈儕儂俁儔儼倆儷倈儉債傾傯僂僨償儻儐儲儺兒兌兗黨蘭關興茲養獸囅內岡冊寫軍農馮衝決況凍淨淒準涼減湊凜幾鳳鳧憑凱擊鑿芻劃劉則剛創刪別剗剄剎劊劌剴劑剮劍剝劇勸辦務勱動勵勁勞勢勳勩勻匭匱區醫華協單賣佔盧鹵臥衛卻廠廳歷厲壓厭厙龎廁釐廂厴廈廚廄廝縣叄參靉靆雙發變敘疊臺葉號嘆嘰後嚇呂嗎唚噸聽啟吳吶嘸囈嘔嚦唄員咼嗆嗚詠嚨嚀噝吒響啞噠嘵嗶噦嘩噲嚌噥喲嘜嗊嘮啢嗩喚嘖嗇囀嚙囉嘽嘯餵噴嘍嚳囁噯噓嚶囑嚕囂團園囪圍圇國圖圓聖壙場阪壞塊堅壇壢壩塢墳墜壟壠壚壘墾堊墊埡墶壋塏堖塒塤堝垵塹墮壪牆壯聲殼壺壼處備復夠頭誇夾奪奩奐奮獎奧妝婦媽嫵嫗媯姍奼婁婭嬈嬌孌娛媧嫻嫿嬰嬋嬸媼嬃嬡嬪嬙嬤孫學孿寧寶實寵審憲宮寬賓寢對尋導壽將爾塵嘗堯尷屍盡層屓屜屆屬屢屨嶼歲豈嶇崗峴嶴嵐島嶺崬巋嶨嶧峽嶢嶠崢巒嶗崍嶮嶄嶸嶔嶁巔鞏巰幣帥師幃帳簾幟帶幀幫幬幘幗冪並廣莊慶廬廡庫應廟龐廢廎廩開異棄弒張彌弳彎彈強歸當錄彠彥徬徹徵徑徠憶懺誌憂愾懷態慫憮慪悵愴憐總懟懌戀恆懇惡慟懨愷惻惱惲悅愨懸慳悞憫驚懼慘懲憊愜慚憚慣慍憤憒願懾憖懣懶懍戇戔戲戧戰戩戱戶撲託執擴捫掃揚擾撫拋摶摳掄搶護報擔擬攏揀擁攔擰撥擇掛摯攣掗撾撻挾撓擋撟掙擠揮撏輓挩撈損撿換搗據擄摑擲撣摻摜攬搵撳攙擱摟攪攜攝攄擺搖擯攤攖撐攆擷擼攛擻攢敵斂斆數齋斕鬥斬斷無舊時曠暘曇暱晝曨顯晉曬曉曄暈暉暫曖術樸機殺雜權桿槓條來楊榪傑極構樅樞棗櫪梘棖槍楓梟櫃檸檉梔柵標棧櫛櫳棟櫨櫟欄樹棲樣欒椏橈楨檔榿橋樺檜槳樁夢檮棶槤檢梲櫺稜槨櫝槧欏橢樓欖榲櫬櫚櫸檟檻檳櫧橫檣櫻櫫櫥櫓櫞檁歡歟歐殲歿殤殘殞殮殫殯毆毀轂畢斃氈毿氌氣氫氬氳彙漢湯洶沈溝沒灃漚瀝淪滄渢溈滬洩濘淚澩瀧瀘濼瀉潑澤涇潔灑窪浹淺漿澆湞溮濁測澮濟瀏滻渾滸濃潯濜塗湧濤澇淶漣潿渦溳渙滌潤澗漲澀澱淵淥漬瀆漸澠漁瀋滲溫灣濕濚潰濺漵漊潷滾滯灧灄滿瀅濾濫灤濱灘澦灕灠瀠瀟瀲濰潛瀦瀂瀾瀨瀕灝滅燈靈災燦煬爐燉煒熗點煉熾爍爛烴燭煙煩燒燁燴燙燼熱煥燜燾熅愛爺牘氂牽犧犢狀獷獁猶狽獮獰獨狹獅獪猙獄猻獫獵獼玀豬貓蝟獻獺璣璵瑒瑪瑋環現瑲璽琺瓏璫琿璡璉瑣瓊瑤璦瓔瓚甕甌電畫暢疇癤療瘧癘瘍癧瘲瘡瘋皰痾癰痙癢瘂癆瘓癇癉瘮瘞瘻癟癱癮癭癩癬癲皚皺皸盞鹽監蓋盜盤瞘眥矓著睜睞瞼睪瞶瞞矚矯磯礬礦碭碼磚硨硯碸礪礱礫礎硜碩硤磽磑礄確礆礙磧磣鹼礡禮禡禕禰禎禱禍稟祿禪離禿稈種積稱穢穠穭稅穌穩穡窮竊竅窵窯竄窩窺竇窶竪競篤筍筆筧箋籠籩築篳篩簹箏籌篔簽簡籙簀篋籜籮簞簫簣簍籃籛籬籪籟糴類秈黏糶糲粵糞糧糝餱緊縶糹糾紆紅紂纖紇約級紈纊紀紉緯紜紘純紕紗綱納紝縱綸紛紙紋紡紵紖紐紓線紺紲紱練組紳細織終縐絆紼絀紹繹經紿綁絨結絝繞絰絎繪給絢絳絡絕絞統綆綃絹繡綌綏縧繼綈績緒綾緓續綺緋綽緔緄繩維綿綬繃綢綯綹綣綜綻綰綠綴緇緙緗緘緬纜緹緲緝縕繢緦綞緞緶線緱縋緩締縷編緡緣縉縛縟縝縫縗縞纏縭縊縑繽縹縵縲纓縮繆繅纈繚繕繒繮繾繰繯繳纘罌網羅罰罷羆羈羥羨翹翽翬耮耬聳恥聶聾職聹聯聵聰肅腸膚骯腎腫脹脅膽勝朧腖臚脛膠脈膾髒臍腦膿臠腳脫腡臉臘醃膕齶膩膃騰臏羶臢輿捨艤艦艙艫艱艷藝節羋薌蕪蘆蓯葦藶莧萇蒼苧蘇薴蘋範莖蘢蔦塋煢繭荊薦薘莢蕘蓽蕎薈薺蕩榮葷滎犖熒蕁藎蓀蔭蕒葒葤藥蒞萊蓮蒔萵薟獲蕕瑩鶯蒓蘀蘿螢營縈蕭薩蔥蕆蕢蔣蔞藍薊蘺蕷鎣驀虆薔蘞藺藹薀蘄蘊藪蘚櫱虜慮虛蟲虯蟣蝨雖蝦蠆蝕蟻螞蠶蠔蜆蠱蠣蟶蠻蟄蛺蟯螄蠐蛻蝸蠟蠅蟈蟬蠍螻蠑螿蟎蠨釁銜補襯袞襖裊褘襪襲襏裝襠褌褳襝褲襇褸襤襴見觀覎規覓視覘覽覺覬覡覿覥覦覯覲覷觴觸觶誾讋譽謄訁計訂訃認譏訐訌討讓訕訖託訓議訊記訒講諱謳詎訝訥許訛論訩訟諷設訪訣證詁訶評詛識詗詐訴診詆謅詞詘詔詖譯詒誆誄試詿詩詰詼誠誅詵話誕詬詮詭詢詣諍該詳詫諢詡譸誡誣語誚誤誥誘誨誑說誦誒請諸諏諾讀諑誹課諉諛誰諗調諂諒諄誶談誼謀諶諜謊諫諧謔謁謂諤諭諼讒諮諳諺諦謎諞諝謨讜謖謝謠謗謚謙謐謹謾謫謭謬譚譖譙讕譜譎讞譴譫讖豶貝貞負貟貢財責賢敗帳貨質販貪貧貶購貯貫貳賤賁貰貼貴貺貸貿費賀貽賊贄賈賄貲賃賂贓資賅贐賕賑賚賒賦賭賫贖賞賜贔賙賡賠賧賴賵贅賻賺賽賾贋贊贇贈贍贏贛赬趙趕趨趲躉躍蹌躒踐躂蹺蹕躚躋踴躊蹤躓躑躡蹣躕躥躪躦軀車軋軌軒軑軔轉軛輪軟轟軲軻轤軸軹軼軤軫轢軺輕軾載輊轎輈輇輅較輒輔輛輦輩輝輥輞輬輟輜輳輻輯轀輸轡轅轄輾轆轍轔辭辯辮邊遼達遷過邁運還這進遠違連遲邇逕跡適選遜遞邐邏遺遙鄧鄺鄔郵鄒鄴鄰郟鄶鄭鄆酈鄖鄲酇醖醱醬釅釃釀採釋裡鑑鑾鏨釒釓釔針釘釗釙釕釷釺釧釤鈒釩釣鍆釹鍚釵鈃鈣鈈鈦鉅鈍鈔鐘鈉鋇鋼鈑鈐鑰欽鈞鎢鈎鈧鈁鈥鈄鈕鈀鈺錢鉦鉗鈷鉢鈳鉕鈽鈸鉞鑽鉬鉭鉀鈿鈾鐵鉑鈴鑠鉛鉚鉋鈰鉉鉈鉍鈮鈹鐸鉶銬銠鉺鋩錏銪鋮鋏鋣鐃銍鐺銅鋁銱銦鎧鍘銖銑鋌銩銛鏵銓鎩鉿銚鉻銘錚銫鉸銥鏟銃鐋銨銀銣鑄鐒鋪鋙錸鋱鏈鏗銷鎖鋰鋥鋤鍋鋯鋨鏽銼鋝鋒鋅鋶鐦鐧銳銻鋃鋟鋦錒錆鍺鍩錯錨錛錡鍀錁錕錩錫錮鑼錘錐錦鑕鍁錈鍃錇錟錠鍵鋸錳錙鍥鍈鍇鏘鍶鍔鍤鍬鍾鍛鎪鍠鍰鎄鍍鎂鏤鎡鐨鎇鏌鎮鎛鎘鑷鎲鐫鎳鎿鎦鎬鎊鎰鎵鑌鎔鏢鏜鏝鏍鏰鏞鏡鏑鏃鏇鏐鐔鐝鐐鏷鑥鐓鑭鐠鑹鏹鐙鑊鐳鐶鐲鐮鐿鑔鑣鑞鑱鑲長門閂閃閆閈閉問闖閏闈閒閎間閔閌悶閘鬧閨聞闥閩閭闓閥閣閡閫鬮閱閬闍閾閹閶鬩閿閽閻閼闡闌闃闠闊闋闔闐闒闕闞闤隊陽陰陣階際陸隴陳陘陝隉隕險隨隱隸雋難雛讎靂霧霽霢靄靚靜靨韃鞽韉韋韌韍韓韙韞韜韻頁頂頃頇項順須頊頑顧頓頎頒頌頏預顱領頗頸頡頰頲頜潁熲頦頤頻頮頹頷頴穎顆題顒顎顓顏額顳顢顛顙顥顫顬顰顴風颺颭颮颯颶颸颼颻飀飄飆飈飛饗饜飠飣飢飥餳飩餼飪飫飭飯飲餞飾飽飼飿飴餌饒餉餄餎餃餏餅餑餖餓餘餒餕餜餛餡館餷饋餶餿饞饁饃餺餾饈饉饅饊饌饢馬馭馱馴馳驅馹駁驢駔駛駟駙駒騶駐駝駑駕驛駘驍罵駰驕驊駱駭駢驫驪騁驗騂駸駿騏騎騍騅騌驌驂騙騭騤騷騖驁騮騫騸驃騾驄驏驟驥驦驤髏髖髕鬢鬹魘魎魚魛魢魷魨魯魴䰾魺鮁鮃鮎鱸鮋鮓鮒鮊鮑鱟鮍鮐鮭鮚鮳鮪鮞鮦鰂鮜鱠鱭鮫鮮鮺鮝鱘鯁鱺鰱鰹鯉鰣鰷鯀鯊鯇鮶鯽鯒鯖鯪鯕鯫鯡鯤鯧鯝鯢鯰鯛鯨鰺鯴鯔鱝鰈鰏鱨鯷鰮鰃鰓鰐鰍鰒鰉鰁鱂鯿鰠鰲鰭鰨鰥鰩鰟鰜鰳鰾鱈鱉鰻鰵鱅䲁鰼鱖鱔鱗鱒鱯鱤鱧鱣䲘鳥鳩雞鳶鳴鳲鷗鴉鶬鴇鴆鴣鶇鸕鴨鴞鴦鴒鴟鴝鴛鷽鴕鷥鷙鴯鴰鵂鴴鵃鴿鸞鴻鵐鵓鸝鵑鵠鵝鵒鷳鵜鵡鵲鶓鵪鵾鵯鵬鵮鶉鶊鵷鷫鶘鶡鶚鶻鶖鷀鶥鶩鷊鷂鶲鶹鶺鷁鶼鶴鷖鸚鷓鷚鷯鷦鷲鷸鷺䴉鸇鷹鸌鸏鸛鸘鹺麥麩麴黃黌黶黷黲黽黿鼉鞀鼴齊齏齒齔齕齗齟齡齙齠齜齦齬齪齲齷龍龔龕龜䃮䥑鎶鉨'
_S2T_TRANS = str.maketrans(_S2T_SRC, _S2T_DST)
_ZHTW_TERMS: tuple[tuple[str, str], ...] = (('界面', '介面'), ('开启', '開啟'), ('JSON 对象', 'JSON 物件'), ('持久配置文件', '持久化設定檔'), ('敏感凭据文件', '敏感憑證檔案'), ('本地配置文件', '本機設定檔'), ('用户配置文件', '使用者設定檔'), ('目标语言代码', '目標語言代碼'), ('字符串数组', '字串陣列'), ('系统剪贴板', '系統剪貼簿'), ('自适应默认', '自適應預設'), ('零端口冲突', '零連接埠衝突'), ('下拉菜单', '下拉選單'), ('交互卡片', '互動卡片'), ('交互命令', '互動指令'), ('交互模式', '互動模式'), ('交互选择', '互動選擇'), ('会话链接', '對話連結'), ('全局默认', '全域預設'), ('凭据文件', '憑證檔案'), ('分享短链', '分享短連結'), ('分享链接', '分享連結'), ('动态配置', '動態設定'), ('占位链接', '佔位連結'), ('反向代理', '反向代理'), ('只读模式', '唯讀模式'), ('后台刷新', '背景重新整理'), ('回环地址', '迴路位址'), ('回车取消', '按 Enter 取消'), ('复制代码', '複製程式碼'), ('外部进程', '外部行程'), ('守护进程', '背景常駐行程'), ('安全配置', '安全設定'), ('工具调用', '工具呼叫'), ('已配置的', '已設定的'), ('帮助信息', '說明訊息'), ('常规文件', '一般檔案'), ('异步任务', '非同步任務'), ('异步派发', '非同步派發'), ('异步轮询', '非同步輪詢'), ('异步返回', '非同步回傳'), ('当前账号', '目前帳號'), ('文本文件', '文字檔'), ('斜杠命令', '斜線指令'), ('斜杠菜单', '斜線選單'), ('日志文件', '日誌檔'), ('未匹配到', '未比對到'), ('本地文件', '本機檔案'), ('本次交互', '本次互動'), ('校验通过', '校驗通過'), ('核心登录', '核心登入'), ('模型默认', '模型預設'), ('流式事件', '串流事件'), ('流式响应', '串流回應'), ('流式请求', '串流請求'), ('流式输出', '串流輸出'), ('流式连接', '串流連線'), ('环境变量', '環境變數'), ('用户配置', '使用者設定'), ('登录状态', '登入狀態'), ('监听地址', '監聽位址'), ('监听端口', '監聽連接埠'), ('直接回车', '直接按 Enter'), ('空闲超时', '閒置逾時'), ('等待超时', '等待逾時'), ('终端用户', '終端使用者'), ('网络异常', '網路異常'), ('自动刷新', '自動重新整理'), ('语言代码', '語言代碼'), ('调用代码', '呼叫程式碼'), ('超时限制', '逾時限制'), ('连续交互', '連續互動'), ('配置中心', '設定中心'), ('配置指南', '設定指南'), ('配置文件', '設定檔'), ('重新登录', '重新登入'), ('页面配置', '頁面設定'), ('默认配置', '預設設定'), ('鼠标左键', '滑鼠左鍵'), ('鼠标滚轮', '滑鼠滾輪'), ('不支持', '不支援'), ('主账号', '主帳號'), ('交互式', '互動式'), ('仅只读', '僅唯讀'), ('代码块', '程式碼區塊'), ('剪贴板', '剪貼簿'), ('单对象', '單一物件'), ('可复现', '可重現'), ('命令行', '命令列'), ('多账号', '多帳號'), ('子命令', '子指令'), ('子进程', '子行程'), ('字符串', '字串'), ('字符数', '字元數'), ('客户端', '用戶端'), ('已登录', '已登入'), ('布尔值', '布林值'), ('文件夹', '資料夾'), ('服务器', '伺服器'), ('服务端', '伺服器端'), ('未登录', '未登入'), ('未通过', '未通過'), ('浏览器', '瀏覽器'), ('源代码', '原始碼'), ('登录态', '登入狀態'), ('登录页', '登入頁'), ('端口号', '連接埠號'), ('触控板', '觸控板'), ('配置值', '設定值'), ('配置块', '設定區塊'), ('配置键', '設定鍵'), ('配置项', '設定項'), ('钥匙串', '鑰匙圈'), ('零配置', '零設定'), ('非流式', '非串流'), ('非登录', '非登入'), ('不准', '不准'), ('交互', '互動'), ('代码', '程式碼'), ('令牌', '權杖'), ('优化', '最佳化'), ('信息', '訊息'), ('全屏', '全螢幕'), ('关系', '關係'), ('兼容', '相容'), ('凭据', '憑證'), ('创建', '建立'), ('刷新', '重新整理'), ('匹配', '比對'), ('占位', '佔位'), ('占用', '佔用'), ('卸载', '解除安裝'), ('只读', '唯讀'), ('合并', '合併'), ('吊销', '撤銷'), ('回复', '回覆'), ('回车', 'Enter'), ('复制', '複製'), ('复合', '複合'), ('复杂', '複雜'), ('复用', '複用'), ('头发', '頭髮'), ('字段', '欄位'), ('字符', '字元'), ('字节', '位元組'), ('对象', '物件'), ('导入', '匯入'), ('导出', '匯出'), ('干净', '乾淨'), ('并发', '並行'), ('异步', '非同步'), ('当前', '目前'), ('恢复', '恢復'), ('手表', '手錶'), ('批准', '批准'), ('插件', '外掛'), ('支持', '支援'), ('数组', '陣列'), ('文件', '檔案'), ('日历', '日曆'), ('日志', '日誌'), ('查看', '檢視'), ('标志', '標誌'), ('汇总', '彙總'), ('沙盒', '沙箱'), ('流式', '串流'), ('游戏', '遊戲'), ('游标', '游標'), ('滚动', '捲動'), ('滚轮', '滾輪'), ('滚选', '捲動選擇'), ('漫游', '漫遊'), ('激活', '啟用'), ('用户', '使用者'), ('登录', '登入'), ('目录', '目錄'), ('禁用', '停用'), ('端口', '連接埠'), ('粘贴', '貼上'), ('线程', '執行緒'), ('终端', '終端機'), ('缓存', '快取'), ('网关', '閘道'), ('网络', '網路'), ('联系', '聯繫'), ('菜单', '選單'), ('调用', '呼叫'), ('账号', '帳號'), ('超时', '逾時'), ('轮换', '輪替'), ('进程', '行程'), ('通过', '透過'), ('配置', '設定'), ('重复', '重複'), ('重置', '重設'), ('鉴权', '鑑權'), ('链接', '連結'), ('面条', '麵條'), ('默认', '預設'), ('鼠标', '滑鼠'))

EXACT_CATALOG: dict[str, dict[str, str]] = {
  "# 2. 联调结束后一键关闭全部公网暴露（域名永久保留）:": {
    "en": "# 2. Disable all public exposure in one command after testing (domain stays reserved):",
    "ja": "# 2. 検証終了後に公開設定を一括停止（ドメインは維持されます）:",
    "ko": "# 2. 테스트 종료 후 공인 노출 일괄 해제(도메인은 영구 유지):",
    "es": "# 2. Desactivar toda exposición pública tras las pruebas (el dominio se conserva):",
    "fr": "# 2. Couper toute exposition publique après les tests (le domaine est conservé) :",
    "de": "# 2. Öffentliche Freigabe nach dem Test per Befehl beenden (Domain bleibt erhalten):"
  },
  "# 3. 联调结束后一键关闭全部公网暴露（域名永久保留）:": {
    "en": "# 3. Disable all public exposure in one command after testing (domain stays reserved):",
    "ja": "# 3. 検証終了後に公開設定を一括停止（ドメインは維持されます）:",
    "ko": "# 3. 테스트 종료 후 공인 노출 일괄 해제(도메인은 영구 유지):",
    "es": "# 3. Desactivar toda exposición pública tras las pruebas (el dominio se conserva):",
    "fr": "# 3. Couper toute exposition publique après les tests (le domaine est conservé) :",
    "de": "# 3. Öffentliche Freigabe nach dem Test per Befehl beenden (Domain bleibt erhalten):"
  },
  "# 由 agx gateway 自动生成；source 后可直接零参数使用 google-genai / OpenAI / Anthropic SDK": {
    "en": "# Auto-generated by agx gateway; source this file to use google-genai / OpenAI / Anthropic SDKs with zero arguments",
    "ja": "# agx gateway により自動生成。source すると google-genai / OpenAI / Anthropic SDK を引数なしで利用可能",
    "ko": "# agx gateway 자동 생성; source 후 google-genai / OpenAI / Anthropic SDK를 무인자로 바로 사용 가능",
    "es": "# Generado automáticamente por agx gateway; haz source para usar los SDK google-genai / OpenAI / Anthropic sin parámetros",
    "fr": "# Généré automatiquement par agx gateway ; sourcez ce fichier pour utiliser les SDK google-genai / OpenAI / Anthropic sans paramètres",
    "de": "# Automatisch von agx gateway erzeugt; nach `source` sind google-genai / OpenAI / Anthropic SDKs ohne Parameter nutzbar"
  },
  "# 由 agx sync 自动生成；可安全 source": {
    "en": "# Auto-generated by agx sync; safe to source",
    "ja": "# agx sync により自動生成（安全に source 可能）",
    "ko": "# agx sync 자동 생성 (안전하게 source 가능)",
    "es": "# Generado automáticamente por agx sync; seguro para hacer source",
    "fr": "# Généré automatiquement par agx sync ; peut être sourcé en toute sécurité",
    "de": "# Automatisch von agx sync erzeugt; sicher per `source` ladbar"
  },
  "(Ctrl+O 展开思考)": {
    "en": "(Ctrl+O to expand thinking)",
    "ja": "(Ctrl+O で思考を展開)",
    "ko": "(Ctrl+O로 사고 과정 펼치기)",
    "es": "(Ctrl+O para expandir pensamiento)",
    "fr": "(Ctrl+O pour déplier la réflexion)",
    "de": "(Ctrl+O zum Ausklappen der Gedanken)"
  },
  "(Enter 发送 · Ctrl+J 换行 · / 补全)": {
    "en": "(Enter send · Ctrl+J newline · / complete)",
    "ja": "(Enter 送信 · Ctrl+J 改行 · / 補完)",
    "ko": "(Enter 전송 · Ctrl+J 줄바꿈 · / 자동완성)",
    "es": "(Enter enviar · Ctrl+J nueva línea · / completar)",
    "fr": "(Entrée envoyer · Ctrl+J saut de ligne · / compléter)",
    "de": "(Enter senden · Ctrl+J Zeilenumbruch · / vervollständigen)"
  },
  "(Enter 确认 · Esc 返回选项)": {
    "en": "(Enter confirm · Esc back to options)",
    "ja": "(Enter 確定 · Esc 選択肢に戻る)",
    "ko": "(Enter 확인 · Esc 옵션으로 돌아가기)",
    "es": "(Enter confirmar · Esc volver a opciones)",
    "fr": "(Entrée confirmer · Échap retour aux options)",
    "de": "(Enter bestätigen · Esc zurück zu Optionen)"
  },
  "(↑/↓ 选择 · Enter 接续 · Esc 关闭)": {
    "en": "(↑/↓ select · Enter resume · Esc close)",
    "ja": "(↑/↓ 選択 · Enter 再開 · Esc 閉じる)",
    "ko": "(↑/↓ 선택 · Enter 이어하기 · Esc 닫기)",
    "es": "(↑/↓ elegir · Enter retomar · Esc cerrar)",
    "fr": "(↑/↓ choisir · Entrée reprendre · Échap fermer)",
    "de": "(↑/↓ wählen · Enter fortsetzen · Esc schließen)"
  },
  "(可选: auto / low / medium / high / max)": {
    "en": "(options: auto / low / medium / high / max)",
    "ja": "(選択可: auto / low / medium / high / max)",
    "ko": "(선택 가능: auto / low / medium / high / max)",
    "es": "(opciones: auto / low / medium / high / max)",
    "fr": "(options : auto / low / medium / high / max)",
    "de": "(Optionen: auto / low / medium / high / max)"
  },
  "(可选: auto / remy / janus / vesper / chat)": {
    "en": "(options: auto / remy / janus / vesper / chat)",
    "ja": "(選択可: auto / remy / janus / vesper / chat)",
    "ko": "(선택 가능: auto / remy / janus / vesper / chat)",
    "es": "(opciones: auto / remy / janus / vesper / chat)",
    "fr": "(options : auto / remy / janus / vesper / chat)",
    "de": "(Optionen: auto / remy / janus / vesper / chat)"
  },
  "(尚未生成，输入 /gw start 或 /gw key 一键生成)": {
    "en": "(not generated yet; type /gw start or /gw key to generate)",
    "ja": "(未生成。/gw start または /gw key で生成)",
    "ko": "(미생성, /gw start 또는 /gw key로 즉시 생성)",
    "es": "(aún no generada; escribe /gw start o /gw key para generarla)",
    "fr": "(non générée ; tapez /gw start ou /gw key pour la créer)",
    "de": "(noch nicht erzeugt; /gw start oder /gw key zum Erstellen eingeben)"
  },
  "(无)": {
    "en": "(none)",
    "ja": "(なし)",
    "ko": "(없음)",
    "es": "(ninguno)",
    "fr": "(aucun)",
    "de": "(keine)"
  },
  "(无标题)": {
    "en": "(untitled)",
    "ja": "(無題)",
    "ko": "(제목 없음)",
    "es": "(sin título)",
    "fr": "(sans titre)",
    "de": "(ohne Titel)"
  },
  "(最终修订)": {
    "en": "(final revision)",
    "ja": "(最終改訂)",
    "ko": "(최종 수정본)",
    "es": "(revisión final)",
    "fr": "(révision finale)",
    "de": "(Endfassung)"
  },
  "(未下发)": {
    "en": "(not issued)",
    "ja": "(未配信)",
    "ko": "(미발급)",
    "es": "(no emitido)",
    "fr": "(non fourni)",
    "de": "(nicht bereitgestellt)"
  },
  "(未同步)": {
    "en": "(not synced)",
    "ja": "(未同期)",
    "ko": "(미동기화)",
    "es": "(no sincronizado)",
    "fr": "(non synchronisé)",
    "de": "(nicht synchronisiert)"
  },
  "(未指定)": {
    "en": "(unspecified)",
    "ja": "(未指定)",
    "ko": "(미지정)",
    "es": "(sin especificar)",
    "fr": "(non spécifié)",
    "de": "(nicht angegeben)"
  },
  "(本地新会话)": {
    "en": "(new local session)",
    "ja": "(新規ローカルセッション)",
    "ko": "(새 로컬 세션)",
    "es": "(nueva sesión local)",
    "fr": "(nouvelle session locale)",
    "de": "(neue lokale Sitzung)"
  },
  "(用户自定义)": {
    "en": "(custom)",
    "ja": "(ユーザー設定)",
    "ko": "(사용자 지정)",
    "es": "(personalizado)",
    "fr": "(personnalisé)",
    "de": "(benutzerdefiniert)"
  },
  " (用户自定义)": {
    "en": " (custom)",
    "ja": " (ユーザー設定)",
    "ko": " (사용자 지정)",
    "es": " (personalizado)",
    "fr": " (personnalisé)",
    "de": " (benutzerdefiniert)"
  },
  "(空)": {
    "en": "(empty)",
    "ja": "(空)",
    "ko": "(비어 있음)",
    "es": "(vacío)",
    "fr": "(vide)",
    "de": "(leer)"
  },
  "(自动)": {
    "en": "(auto)",
    "ja": "(自動)",
    "ko": "(자동)",
    "es": "(auto)",
    "fr": "(auto)",
    "de": "(auto)"
  },
  "(默认)": {
    "en": "(default)",
    "ja": "(既定)",
    "ko": "(기본값)",
    "es": "(predeterminado)",
    "fr": "(par défaut)",
    "de": "(Standard)"
  },
  " (默认)": {
    "en": " (default)",
    "ja": " (既定)",
    "ko": " (기본값)",
    "es": " (predeterminado)",
    "fr": " (par défaut)",
    "de": " (Standard)"
  },
  "**用户**": {
    "en": "**User**",
    "ja": "**ユーザー**",
    "ko": "**사용자**",
    "es": "**Usuario**",
    "fr": "**Utilisateur**",
    "de": "**Benutzer**"
  },
  "---\ndescription: \"Gemini Web · 关闭转发 — 恢复宿主模型直接回答\"\n---\n\n1. Read `host_session_key` from `[Gemini Web Selector Context]` (fallback: `<workspace-folder-name>-claude`).\n2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from MCP server `agx`).\n3. Confirm in one concise line: `✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主模型直接回答。`": {
    "en": "---\ndescription: \"Gemini Web · Disable Relay — Return to direct host model responses\"\n---\n\n1. Read `host_session_key` from `[Gemini Web Selector Context]` (fallback: `<workspace-folder-name>-claude`).\n2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from MCP server `agx`).\n3. Confirm in one concise line: `✦ Disabled Gemini Web Subagent relay; subsequent turns will be answered directly by the host model.`"
  },
  "---\nname: gemini-mcp\ndescription: >-\n  管理 Gemini Web MCP 会话绑定、查看当前账号实时可选模型（`/gemini-mcp models`）、绑定分享短链（`bind`）或开关轻量 Subagent 转发。\n---\n\n# `/gemini-mcp` — Advanced Session & Model Control (Subagent-Backed)\n\nUse `session_key` = active host `Conversation ID` (from `[Gemini Web Selector Context]` or `<user_information>`).\n\n- `/gemini-mcp` or `/gemini-mcp models` / `status`: call `agx_mcp_model(session_key=...)` and display the account's live `selectable_models`, active model, effort, `conversation_id`, and `relay_enabled` status.\n- `/gemini-mcp on [model] [effort]` or `/gemini-mcp <model> [effort]`: call `agx_mcp_model(session_key=..., relay_enabled=True, model=..., effort=...)`. All subsequent turns are forwarded via the lightweight `flash_lite` subagent `gemini-web`.\n- `/gemini-mcp bind <c_xxx|url|share_link>`: call `agx_mcp_model(session_key=..., relay_enabled=True, bind_conversation=...)`.\n- `/gemini-mcp reset`: call `agx_mcp_model(session_key=..., reset_context=True)`.\n- `/gemini-mcp off`: call `agx_mcp_model(session_key=..., relay_enabled=False)`.": {
    "en": "---\nname: gemini-mcp\ndescription: >-\n  Manage Gemini Web MCP session bindings, list live selectable models (`/gemini-mcp models`), bind share links (`bind`), or toggle lightweight Subagent forwarding.\n---\n\n# `/gemini-mcp` — Advanced Session & Model Control (Subagent-Backed)\n\nUse `session_key` = active host `Conversation ID` (from `[Gemini Web Selector Context]` or `<user_information>`).\n\n- `/gemini-mcp` or `/gemini-mcp models` / `status`: call `agx_mcp_model(session_key=...)` and display the account's live `selectable_models`, active model, effort, `conversation_id`, and `relay_enabled` status.\n- `/gemini-mcp on [model] [effort]` or `/gemini-mcp <model> [effort]`: call `agx_mcp_model(session_key=..., relay_enabled=True, model=..., effort=...)`. All subsequent turns are forwarded via the lightweight `flash_lite` subagent `gemini-web`.\n- `/gemini-mcp bind <c_xxx|url|share_link>`: call `agx_mcp_model(session_key=..., relay_enabled=True, bind_conversation=...)`.\n- `/gemini-mcp reset`: call `agx_mcp_model(session_key=..., reset_context=True)`.\n- `/gemini-mcp off`: call `agx_mcp_model(session_key=..., relay_enabled=False)`."
  },
  "---\nname: gemini-web-off\ndescription: >-\n  Gemini Web · 关闭转发 — 退出轻量 Subagent 网页转发模式，恢复当前宿主模型直接回答\n---\n\n# `/gemini-web-off` — Disable Gemini Web Subagent Relay\n\n1. Read `host_session_key` from `[Gemini Web Selector Context]` or `<user_information>` `Conversation ID`.\n2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from server `agx-relay_gemini` or `agx`).\n3. Confirm in one concise line: `✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主当前模型直接回答（远端 c_xxx 会话记录已保留，随时可重新开启接续）。`": {
    "en": "---\nname: gemini-web-off\ndescription: >-\n  Gemini Web · Disable Relay — Exit lightweight Subagent web forwarding and return to direct host model responses\n---\n\n# `/gemini-web-off` — Disable Gemini Web Subagent Relay\n\n1. Read `host_session_key` from `[Gemini Web Selector Context]` or `<user_information>` `Conversation ID`.\n2. Call MCP tool `agx_mcp_model(session_key=<host_session_key>, relay_enabled=False)` (from server `agx-relay_gemini` or `agx`).\n3. Confirm in one concise line: `✦ Disabled Gemini Web Subagent relay; subsequent turns return to the host model (remote c_xxx session is preserved and can be resumed anytime).`"
  },
  "--wait 剪贴板监听模式仅支持 macOS；请改用 --chrome、--from-stdin 或 --file。": {
    "en": "--wait clipboard watch mode is only supported on macOS; use --chrome, --from-stdin, or --file instead.",
    "ja": "--wait クリップボード監視は macOS 専用です。--chrome、--from-stdin、または --file を使用してください。",
    "ko": "--wait 클립보드 감시 모드는 macOS만 지원합니다. --chrome, --from-stdin 또는 --file을 사용하세요.",
    "es": "El modo de escucha de portapapeles --wait solo es compatible con macOS; usa --chrome, --from-stdin o --file.",
    "fr": "Le mode d'écoute du presse-papiers --wait n'est pris en charge que sur macOS ; utilisez --chrome, --from-stdin ou --file.",
    "de": "Der Zwischenablage-Überwachungsmodus --wait wird nur unter macOS unterstützt; nutzen Sie --chrome, --from-stdin oder --file."
  },
  "-d '{\"contents\":[{\"role\":\"user\",\"parts\":[{\"text\":\"你好，用一句话介绍自己\"}]}],\"generationConfig\":{\"thinkingConfig\":{\"thinkingLevel\":\"HIGH\",\"includeThoughts\":true}}}'": {
    "en": "-d '{\"contents\":[{\"role\":\"user\",\"parts\":[{\"text\":\"Hello, introduce yourself in one sentence\"}]}],\"generationConfig\":{\"thinkingConfig\":{\"thinkingLevel\":\"HIGH\",\"includeThoughts\":true}}}'"
  },
  "/continue 的别名": {
    "en": "Alias for /continue",
    "ja": "/continue の別名",
    "ko": "/continue 별칭",
    "es": "Alias de /continue",
    "fr": "Alias de /continue",
    "de": "Alias für /continue"
  },
  "/copy [code|编号]        复制最新回复或指定代码块（默认可直接鼠标拖选复制）": {
    "en": "/copy [code|index]       Copy latest reply or code block (mouse drag-to-copy works by default)",
    "ja": "/copy [code|番号]        最新の回答または指定コードブロックをコピー（標準でマウス選択コピー可）",
    "ko": "/copy [code|번호]        최근 응답 또는 지정 코드 블록 복사(기본 마우스 드래그 복사 가능)",
    "es": "/copy [code|núm]         Copiar última respuesta o bloque de código (arrastrar con ratón activo por defecto)",
    "fr": "/copy [code|n°]          Copier la dernière réponse ou un bloc de code (sélection souris active par défaut)",
    "de": "/copy [code|Nr]          Letzte Antwort oder Codeblock kopieren (Maus-Markieren standardmäßig aktiv)"
  },
  "/e, /effort [档位]": {
    "en": "/e, /effort [level]",
    "ja": "/e, /effort [強度]",
    "ko": "/e, /effort [단계]",
    "es": "/e, /effort [nivel]",
    "fr": "/e, /effort [niveau]",
    "de": "/e, /effort [Stufe]"
  },
  "/e, /effort [档位]       切换思考强度（auto / low / medium / high / max）": {
    "en": "/e, /effort [level]      Switch thinking effort (auto / low / medium / high / max)",
    "ja": "/e, /effort [強度]       思考強度を切り替え（auto / low / medium / high / max）",
    "ko": "/e, /effort [단계]       사고 강도 전환 (auto / low / medium / high / max)",
    "es": "/e, /effort [nivel]      Cambiar intensidad de pensamiento (auto / low / medium / high / max)",
    "fr": "/e, /effort [niveau]     Changer l'intensité de réflexion (auto / low / medium / high / max)",
    "de": "/e, /effort [Stufe]      Denkintensität wechseln (auto / low / medium / high / max)"
  },
  "/effort 的简写": {
    "en": "Shorthand for /effort",
    "ja": "/effort の短縮形",
    "ko": "/effort 단축 명령",
    "es": "Abreviatura de /effort",
    "fr": "Raccourci de /effort",
    "de": "Kurzform für /effort"
  },
  "/export [路径]           导出当前会话为 0600 Markdown（提问支持 @文件路径 内联）": {
    "en": "/export [path]           Export current session as 0600 Markdown (prompts support inline @filepath)",
    "ja": "/export [パス]           現在のセッションを 0600 Markdown に出力（質問で @ファイルパス 添付可）",
    "ko": "/export [경로]           현재 세션을 0600 Markdown으로 내보내기(질문 시 @파일경로 인라인 지원)",
    "es": "/export [ruta]           Exportar sesión actual a Markdown 0600 (soporta @ruta en prompts)",
    "fr": "/export [chemin]         Exporter la session en Markdown 0600 (supporte @fichier en ligne)",
    "de": "/export [Pfad]           Aktuelle Sitzung als 0600-Markdown exportieren (@Dateipfad im Prompt möglich)"
  },
  "/feature [auto|remy|janus|vesper|chat]  切换 Agent 子模式": {
    "en": "/feature [auto|remy|janus|vesper|chat]  Switch Agent sub-mode",
    "ja": "/feature [auto|remy|janus|vesper|chat]  Agent サブモードを切り替え",
    "ko": "/feature [auto|remy|janus|vesper|chat]  Agent 하위 모드 전환",
    "es": "/feature [auto|remy|janus|vesper|chat]  Cambiar submodo de Agent",
    "fr": "/feature [auto|remy|janus|vesper|chat]  Changer le sous-mode Agent",
    "de": "/feature [auto|remy|janus|vesper|chat]  Agent-Untermodus wechseln"
  },
  "/feature [子模式]": {
    "en": "/feature [mode]",
    "ja": "/feature [モード]",
    "ko": "/feature [하위모드]",
    "es": "/feature [submodo]",
    "fr": "/feature [sous-mode]",
    "de": "/feature [Modus]"
  },
  "/gateway 的简写": {
    "en": "Shorthand for /gateway",
    "ja": "/gateway の短縮形",
    "ko": "/gateway 단축 명령",
    "es": "Abreviatura de /gateway",
    "fr": "Raccourci de /gateway",
    "de": "Kurzform für /gateway"
  },
  "/gw start [端口]         在 TUI 内启动 Vertex AI 兼容 API 网关": {
    "en": "/gw start [port]         Start Vertex AI-compatible API gateway inside TUI",
    "ja": "/gw start [ポート]       TUI 内で Vertex AI 互換 API ゲートウェイを起動",
    "ko": "/gw start [포트]         TUI 내에서 Vertex AI 호환 API 게이트웨이 시작",
    "es": "/gw start [puerto]       Iniciar pasarela API compatible con Vertex AI en la TUI",
    "fr": "/gw start [port]         Démarrer la passerelle API compatible Vertex AI dans le TUI",
    "de": "/gw start [Port]         Vertex-AI-kompatibles API-Gateway im TUI starten"
  },
  "/gw stop / status / key / rotate / snippet / copy  管理网关与 Vertex Key": {
    "en": "/gw stop / status / key / rotate / snippet / copy  Manage gateway & Vertex keys",
    "ja": "/gw stop / status / key / rotate / snippet / copy  ゲートウェイと Vertex キーを管理",
    "ko": "/gw stop / status / key / rotate / snippet / copy  게이트웨이 및 Vertex 키 관리",
    "es": "/gw stop / status / key / rotate / snippet / copy  Gestionar pasarela y claves Vertex",
    "fr": "/gw stop / status / key / rotate / snippet / copy  Gérer la passerelle et les clés Vertex",
    "de": "/gw stop / status / key / rotate / snippet / copy  Gateway & Vertex-Keys verwalten"
  },
  "/gw 的完整写法": {
    "en": "Full form of /gw",
    "ja": "/gw の正式名",
    "ko": "/gw 전체 명령",
    "es": "Forma completa de /gw",
    "fr": "Forme complète de /gw",
    "de": "Vollform von /gw"
  },
  "/gw, /key [子命令]": {
    "en": "/gw, /key [subcmd]",
    "ja": "/gw, /key [サブコマンド]",
    "ko": "/gw, /key [하위명령]",
    "es": "/gw, /key [subcomando]",
    "fr": "/gw, /key [sous-cmd]",
    "de": "/gw, /key [Unterbefehl]"
  },
  "/help 命令  /m 换模型  /e 强度  /think 思考  /new 新会话  /exit 退出": {
    "en": "/help cmds  /m model  /e effort  /think thoughts  /new reset  /exit quit",
    "ja": "/help 一覧  /m モデル  /e 強度  /think 思考  /new 新規  /exit 終了",
    "ko": "/help 명령  /m 모델  /e 강도  /think 사고  /new 새세션  /exit 종료",
    "es": "/help cmds  /m modelo  /e nivel  /think pensar  /new nueva  /exit salir",
    "fr": "/help cmds  /m modèle  /e effort  /think pensée  /new nouv.  /exit quitter",
    "de": "/help Befehle  /m Modell  /e Stufe  /think Denken  /new Neu  /exit Beenden"
  },
  "/help 帮助 · /m 换模型 · /e 强度 · /gw start 启Vertex网关 · /key 查Key · /exit 退出": {
    "en": "/help help · /m model · /e effort · /gw start Vertex GW · /key API key · /exit quit",
    "ja": "/help ヘルプ · /m モデル · /e 強度 · /gw start Vertex起動 · /key キー確認 · /exit 終了",
    "ko": "/help 도움말 · /m 모델 · /e 강도 · /gw start 게이트웨이 시작 · /key 키 확인 · /exit 종료",
    "es": "/help ayuda · /m modelo · /e nivel · /gw start pasarela Vertex · /key clave · /exit salir",
    "fr": "/help aide · /m modèle · /e effort · /gw start passerelle Vertex · /key clé · /exit quitter",
    "de": "/help Hilfe · /m Modell · /e Stufe · /gw start Vertex-GW · /key Key · /exit Beenden"
  },
  "/m, /model [代号]": {
    "en": "/m, /model [alias]",
    "ja": "/m, /model [モデル名]",
    "ko": "/m, /model [모델명]",
    "es": "/m, /model [modelo]",
    "fr": "/m, /model [modèle]",
    "de": "/m, /model [Modell]"
  },
  "/m, /model [代号]        热切模型（如 /m carbon / neon / hydrogen / pro）": {
    "en": "/m, /model [alias]       Hot-switch model (e.g. /m carbon / neon / hydrogen / pro)",
    "ja": "/m, /model [モデル名]    モデルを即時切替（例: /m carbon / neon / hydrogen / pro）",
    "ko": "/m, /model [모델명]      모델 즉시 전환 (예: /m carbon / neon / hydrogen / pro)",
    "es": "/m, /model [modelo]      Cambiar modelo en caliente (ej. /m carbon / neon / hydrogen / pro)",
    "fr": "/m, /model [modèle]      Changer de modèle à chaud (ex. /m carbon / neon / hydrogen / pro)",
    "de": "/m, /model [Modell]      Modell im Betrieb wechseln (z. B. /m carbon / neon / hydrogen / pro)"
  },
  "/markdown 的简写": {
    "en": "Shorthand for /markdown",
    "ja": "/markdown の短縮形",
    "ko": "/markdown 단축 명령",
    "es": "Abreviatura de /markdown",
    "fr": "Raccourci de /markdown",
    "de": "Kurzform für /markdown"
  },
  "/md [auto|plain|raw]     切换去 Markdown 清洗模式": {
    "en": "/md [auto|plain|raw]     Switch Markdown formatting / cleanup mode",
    "ja": "/md [auto|plain|raw]     Markdown 整形・除去モードを切り替え",
    "ko": "/md [auto|plain|raw]     Markdown 정제 모드 전환",
    "es": "/md [auto|plain|raw]     Cambiar modo de limpieza Markdown",
    "fr": "/md [auto|plain|raw]     Changer le mode de nettoyage Markdown",
    "de": "/md [auto|plain|raw]     Markdown-Bereinigungsmodus wechseln"
  },
  "/md 的完整写法": {
    "en": "Full form of /md",
    "ja": "/md の正式名",
    "ko": "/md 전체 명령",
    "es": "Forma completa de /md",
    "fr": "Forme complète de /md",
    "de": "Vollform von /md"
  },
  "/md, /markdown [模式]": {
    "en": "/md, /markdown [mode]",
    "ja": "/md, /markdown [モード]",
    "ko": "/md, /markdown [모드]",
    "es": "/md, /markdown [modo]",
    "fr": "/md, /markdown [mode]",
    "de": "/md, /markdown [Modus]"
  },
  "/mode [http|webchannel]  切换上游 BG3 通道": {
    "en": "/mode [http|webchannel]  Switch upstream BG3 transport channel",
    "ja": "/mode [http|webchannel]  上流 BG3 通信チャネルを切り替え",
    "ko": "/mode [http|webchannel]  업스트림 BG3 전송 채널 전환",
    "es": "/mode [http|webchannel]  Cambiar canal de transporte BG3",
    "fr": "/mode [http|webchannel]  Changer le canal de transport BG3",
    "de": "/mode [http|webchannel]  Upstream-BG3-Transportkanal wechseln"
  },
  "/mode [通道]": {
    "en": "/mode [transport]",
    "ja": "/mode [チャネル]",
    "ko": "/mode [채널]",
    "es": "/mode [canal]",
    "fr": "/mode [canal]",
    "de": "/mode [Kanal]"
  },
  "/model 的简写": {
    "en": "Shorthand for /model",
    "ja": "/model の短縮形",
    "ko": "/model 단축 명령",
    "es": "Abreviatura de /model",
    "fr": "Raccourci de /model",
    "de": "Kurzform für /model"
  },
  "/models / /status / /history / /list [条数] [all] / /sync / /clear / /exit": {
    "en": "/models / /status / /history / /list [count] [all] / /sync / /clear / /exit",
    "ja": "/models / /status / /history / /list [件数] [all] / /sync / /clear / /exit",
    "ko": "/models / /status / /history / /list [개수] [all] / /sync / /clear / /exit",
    "es": "/models / /status / /history / /list [núm] [all] / /sync / /clear / /exit",
    "fr": "/models / /status / /history / /list [nb] [all] / /sync / /clear / /exit",
    "de": "/models / /status / /history / /list [Anzahl] [all] / /sync / /clear / /exit"
  },
  "/mouse                   开关鼠标滚轮捕获（默认关闭，保持自由划选复制）": {
    "en": "/mouse                   Toggle mouse wheel capture (off by default for free drag-to-copy)",
    "ja": "/mouse                   マウスホイール捕捉を切替（標準オフでドラッグ選択コピー優先）",
    "ko": "/mouse                   마우스 휠 캡처 토글 (기본 꺼짐, 드래그 복사 유지)",
    "es": "/mouse                   Alternar captura de rueda de ratón (apagada por defecto para copiar libremente)",
    "fr": "/mouse                   Basculer la capture molette souris (désactivée par défaut pour copier au clic)",
    "de": "/mouse                   Mausrad-Erfassung umschalten (standardmäßig aus für freies Markieren/Kopieren)"
  },
  "/new / /resume [关键字/ID] / /more [轮数] / /top / /bottom / /pick [编号] / /save": {
    "en": "/new / /resume [keyword/ID] / /more [turns] / /top / /bottom / /pick [index] / /save",
    "ja": "/new / /resume [検索語/ID] / /more [件数] / /top / /bottom / /pick [番号] / /save",
    "ko": "/new / /resume [키워드/ID] / /more [턴수] / /top / /bottom / /pick [번호] / /save",
    "es": "/new / /resume [filtro/ID] / /more [turnos] / /top / /bottom / /pick [núm] / /save",
    "fr": "/new / /resume [filtre/ID] / /more [tours] / /top / /bottom / /pick [n°] / /save",
    "de": "/new / /resume [Filter/ID] / /more [Runden] / /top / /bottom / /pick [Nr] / /save"
  },
  "/pick [编号]": {
    "en": "/pick [index]",
    "ja": "/pick [番号]",
    "ko": "/pick [번호]",
    "es": "/pick [núm]",
    "fr": "/pick [n°]",
    "de": "/pick [Nr]"
  },
  "/resume [关键字/链接]    弹出 Gemini 网页全部历史会话选择器（实时打字过滤）": {
    "en": "/resume [keyword/URL]    Open Gemini Web conversation history picker (live search filter)",
    "ja": "/resume [検索語/URL]     Gemini Web 履歴セッション選択パネルを開く（リアルタイム検索）",
    "ko": "/resume [키워드/링크]    Gemini 웹 전체 대화 기록 선택기 열기 (실시간 입력 필터링)",
    "es": "/resume [filtro/URL]     Abrir selector de historial de sesiones Gemini Web (filtro en vivo)",
    "fr": "/resume [filtre/URL]     Ouvrir le sélecteur d'historique Gemini Web (filtrage en direct)",
    "de": "/resume [Filter/URL]     Gemini-Web-Sitzungsverlauf öffnen (Echtzeit-Suchfilter)"
  },
  "/resume 的别名（直接选择或接续网页历史会话）": {
    "en": "Alias for /resume (pick or continue a Gemini Web session)",
    "ja": "/resume の別名（Web 履歴セッションを選択・再開）",
    "ko": "/resume 별칭 (웹 대화 기록 선택 및 이어하기)",
    "es": "Alias de /resume (elegir o continuar sesión de Gemini Web)",
    "fr": "Alias de /resume (choisir ou reprendre une session Gemini Web)",
    "de": "Alias für /resume (Gemini-Web-Sitzung auswählen oder fortsetzen)"
  },
  "/think [模式]": {
    "en": "/think [mode]",
    "ja": "/think [モード]",
    "ko": "/think [모드]",
    "es": "/think [modo]",
    "fr": "/think [mode]",
    "de": "/think [Modus]"
  },
  "/think [模式]            切换思考展示并重绘（expanded / compact / off）": {
    "en": "/think [mode]            Switch thinking display & redraw (expanded / compact / off)",
    "ja": "/think [モード]          思考表示を切り替えて再描画（expanded / compact / off）",
    "ko": "/think [모드]            사고 과정 표시 전환 및 즉시 갱신 (expanded / compact / off)",
    "es": "/think [modo]            Cambiar visualización de pensamiento y redibujar (expanded / compact / off)",
    "fr": "/think [mode]            Changer l'affichage de réflexion et redessiner (expanded / compact / off)",
    "de": "/think [Modus]           Gedankenanzeige wechseln & neu zeichnen (expanded / compact / off)"
  },
  "/think 的别名": {
    "en": "Alias for /think",
    "ja": "/think の別名",
    "ko": "/think 별칭",
    "es": "Alias de /think",
    "fr": "Alias de /think",
    "de": "Alias für /think"
  },
  "1. 在聊天框输入 `/gemini-web` 直接从下拉列表中点选（零参数回车即切换）：": {
    "en": "1. Type `/gemini-web` in the chat input and select directly from the dropdown menu (press Enter with no args to switch):",
    "ja": "1. チャット欄に `/gemini-web` と入力し、ドロップダウンから直接選択（引数なし Enter で切替）：",
    "ko": "1. 채팅창에 `/gemini-web`을 입력하고 드롭다운 메뉴에서 바로 선택(무인자 Enter로 전환):",
    "es": "1. Escribe `/gemini-web` en el chat y elige directamente del menú desplegable (pulsa Enter sin argumentos):",
    "fr": "1. Tapez `/gemini-web` dans le chat et choisissez directement dans le menu déroulant (Entrée sans argument) :",
    "de": "1. `/gemini-web` im Chat eingeben und direkt aus dem Dropdown-Menü wählen (Enter ohne Argumente):"
  },
  "1. 打开开发者工具 (Command + Option + I) -> 切到 Network 面板并刷新页面；": {
    "en": "1. Open DevTools (Command + Option + I) -> switch to the Network tab and reload the page;",
    "ja": "1. 開発者ツール (Command + Option + I) を開き、Network タブに切り替えてページを再読み込みします；",
    "ko": "1. 개발자 도구(Command + Option + I) 열기 -> Network 탭으로 이동 후 페이지 새로고침;",
    "es": "1. Abre DevTools (Command + Option + I) -> ve a la pestaña Network y recarga la página;",
    "fr": "1. Ouvrez les outils de développement (Command + Option + I) -> onglet Network puis actualisez la page ;",
    "de": "1. Entwicklertools öffnen (Command + Option + I) -> zum Tab Network wechseln und Seite neu laden;"
  },
  "154 安全确认门禁：仅在已向终端用户展示完整风险并获明确同意后才可设为 true": {
    "en": "154 safety confirmation gate: set to true ONLY after showing the full risk details to the end user and receiving explicit approval",
    "ja": "154 安全確認ゲート: エンドユーザーにリスクと詳細を提示し、明示的な同意を得た場合のみ true に設定可能",
    "ko": "154 보안 승인 게이트: 최종 사용자에게 전체 위험과 세부 정보를 보여주고 명시적 동의를 받은 후에만 true로 설정",
    "es": "Puerta de seguridad 154: establecer en true SOLO tras mostrar todos los riesgos al usuario final y obtener su consentimiento explícito",
    "fr": "Garde-fou de sécurité 154 : mettre à true UNIQUEMENT après avoir affiché les risques complets à l'utilisateur et obtenu son accord explicite",
    "de": "154-Sicherheitsfreigabe: NUR auf true setzen, nachdem dem Endnutzer alle Risiken gezeigt wurden und ausdrückliche Zustimmung vorliegt"
  },
  "2. 或在 `/agents` 选择器中直接选 `gemini-web`（支持会话中途随时切模型，远端上下文不断连）": {
    "en": "2. Or select `gemini-web` directly in the `/agents` picker (supports mid-session model switching with continuous remote context)",
    "ja": "2. または `/agents` セレクタで `gemini-web` を直接選択（会話途中のモデル切替でもリモート文脈を維持）",
    "ko": "2. 또는 `/agents` 선택기에서 `gemini-web`을 직접 선택(대화 중 모델 전환 시에도 원격 컨텍스트 유지)",
    "es": "2. O elige `gemini-web` en el selector `/agents` (permite cambiar de modelo a mitad de sesión manteniendo el contexto remoto)",
    "fr": "2. Ou sélectionnez `gemini-web` dans `/agents` (changement de modèle en cours de session sans perdre le contexte distant)",
    "de": "2. Oder `gemini-web` direkt im `/agents`-Menü wählen (Modellwechsel mitten im Gespräch ohne Kontextverlust)"
  },
  "2. 点击任意发往 gemini.google.com 的请求（如 agent 或 batchexecute）；": {
    "en": "2. Click any request sent to gemini.google.com (such as `agent` or `batchexecute`);",
    "ja": "2. gemini.google.com 宛ての任意のリクエスト（`agent` や `batchexecute` など）をクリック；",
    "ko": "2. gemini.google.com으로 전송된 요청(`agent` 또는 `batchexecute` 등)을 클릭;",
    "es": "2. Haz clic en cualquier petición enviada a gemini.google.com (como `agent` o `batchexecute`);",
    "fr": "2. Cliquez sur une requête envoyée à gemini.google.com (par ex. `agent` ou `batchexecute`) ;",
    "de": "2. Klicken Sie auf eine Anfrage an gemini.google.com (z. B. `agent` oder `batchexecute`);"
  },
  "3. Confirm in one concise line: `✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主当前模型直接回答（远端 c_xxx 会话记录已保留，随时可重新开启接续）。`": {
    "en": "3. Confirm in one concise line: `✦ Disabled Gemini Web Subagent relay; subsequent turns return to the host model (remote c_xxx session is preserved and can be resumed anytime).`"
  },
  "3. Confirm in one concise line: `✦ 已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主模型直接回答。`": {
    "en": "3. Confirm in one concise line: `✦ Disabled Gemini Web Subagent relay; subsequent turns will be answered directly by the host model.`"
  },
  "3. 右键该请求 -> Copy -> Copy as cURL（复制完切回终端即自动开始同步）。": {
    "en": "3. Right-click the request -> Copy -> Copy as cURL (switch back to the terminal and sync starts automatically).",
    "ja": "3. 右クリック -> Copy -> Copy as cURL を選択（ターミナルに戻ると自動で同期が開始されます）。",
    "ko": "3. 우클릭 -> Copy -> Copy as cURL 선택(터미널로 돌아오면 자동으로 동기화가 시작됩니다).",
    "es": "3. Clic derecho -> Copy -> Copy as cURL (al volver a la terminal la sincronización comenzará automáticamente).",
    "fr": "3. Clic droit -> Copy -> Copy as cURL (revenez au terminal pour lancer la synchronisation automatiquement).",
    "de": "3. Rechtsklick -> Copy -> Copy as cURL (beim Wechsel zurück ins Terminal startet die Synchronisierung automatisch)."
  },
  "<details><summary>思考过程摘要</summary>": {
    "en": "<details><summary>Thinking Summary</summary>",
    "ja": "<details><summary>思考プロセス要約</summary>",
    "ko": "<details><summary>사고 과정 요약</summary>",
    "es": "<details><summary>Resumen de pensamiento</summary>",
    "fr": "<details><summary>Résumé de la réflexion</summary>",
    "de": "<details><summary>Gedankenzusammenfassung</summary>"
  },
  "Agent 会话": {
    "en": "Agent sessions",
    "ja": "Agent セッション",
    "ko": "Agent 세션",
    "es": "Sesiones Agent",
    "fr": "Sessions Agent",
    "de": "Agent-Sitzungen"
  },
  "Agent 子模式": {
    "en": "Agent Sub-mode",
    "ja": "Agent サブモード",
    "ko": "Agent 하위 모드",
    "es": "Submodo de Agent",
    "fr": "Sous-mode Agent",
    "de": "Agent-Untermodus"
  },
  "Agent 子模式 (auto 自动检测 / remy 标准沙盒 / janus / vesper / chat 普通网页对话)": {
    "en": "Agent sub-mode (auto detect / remy standard sandbox / janus / vesper / chat standard web chat)",
    "ja": "Agent サブモード (auto 自動検出 / remy 標準サンドボックス / janus / vesper / chat 通常Webチャット)",
    "ko": "Agent 하위 모드 (auto 자동 감지 / remy 표준 샌드박스 / janus / vesper / chat 일반 웹 채팅)",
    "es": "Submodo de Agent (auto detección / remy sandbox estándar / janus / vesper / chat web estándar)",
    "fr": "Sous-mode Agent (auto détection / remy sandbox standard / janus / vesper / chat web standard)",
    "de": "Agent-Untermodus (auto Erkennung / remy Standard-Sandbox / janus / vesper / chat Web-Chat)"
  },
  "Agent 状态更新:": {
    "en": "Agent status updates:",
    "ja": "Agent ステータス更新:",
    "ko": "Agent 상태 업데이트:",
    "es": "Estado del Agent:",
    "fr": "État de l'Agent :",
    "de": "Agent-Status:"
  },
  "Anthropic 兼容接口 (Claude Code `/model` 直选 - curl):": {
    "en": "Anthropic-compatible API (Claude Code `/model` direct selection - curl):",
    "ja": "Anthropic 互換 API (Claude Code `/model` 直接選択 - curl):",
    "ko": "Anthropic 호환 API (Claude Code `/model` 직접 선택 - curl):",
    "es": "API compatible con Anthropic (selección directa `/model` en Claude Code - curl):",
    "fr": "API compatible Anthropic (sélection directe `/model` dans Claude Code - curl) :",
    "de": "Anthropic-kompatible API (Claude Code `/model`-Direktauswahl - curl):"
  },
  "Antigravity CLI (`agy` 单会话接管 `/model`):": {
    "en": "Antigravity CLI (`agy` single-session `/model` routing):",
    "ja": "Antigravity CLI (`agy` 単一セッション `/model` 接続):",
    "ko": "Antigravity CLI (`agy` 단일 세션 `/model` 연동):",
    "es": "Antigravity CLI (enrutamiento `/model` por sesión en `agy`):",
    "fr": "Antigravity CLI (routage `/model` par session dans `agy`) :",
    "de": "Antigravity CLI (`agy` Einzelsitzungs-`/model`-Routing):"
  },
  "Bidi WebChannel 总开关 (enableBidiStreamingForChat)": {
    "en": "Bidi WebChannel master switch (enableBidiStreamingForChat)"
  },
  "Bidi 放行 mode 42/43": {
    "en": "Bidi allow mode 42/43"
  },
  "Bidi 连接预热 (Ame)": {
    "en": "Bidi connection prewarm (Ame)"
  },
  "BotGuard 签名开关 (qOb)": {
    "en": "BotGuard signature switch (qOb)"
  },
  "Claude Code (`/model` 切换 Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):": {
    "en": "Claude Code (`/model` switch: Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):",
    "ja": "Claude Code (`/model` 切替: Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):",
    "ko": "Claude Code (`/model` 전환: Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):",
    "es": "Claude Code (cambio `/model`: Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):",
    "fr": "Claude Code (bascule `/model` : Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen) :",
    "de": "Claude Code (`/model`-Wechsel: Opus=4 Carbon Max / Sonnet=4 Neon XHigh / Haiku=4 Hydrogen):"
  },
  "Codex CLI (`/model` 切换 + Responses API 工具调用):": {
    "en": "Codex CLI (`/model` switching + Responses API tool calling):",
    "ja": "Codex CLI (`/model` 切替 + Responses API ツール呼び出し):",
    "ko": "Codex CLI (`/model` 전환 + Responses API 도구 호출):",
    "es": "Codex CLI (cambio `/model` + llamada de herramientas Responses API):",
    "fr": "Codex CLI (bascule `/model` + appels d'outils Responses API) :",
    "de": "Codex CLI (`/model`-Wechsel + Responses-API-Tool-Calling):"
  },
  "Codex CLI (`/model` 切换 + Responses API 工具调用):\n  零配置临时启动:    agx launch codex\n  持久化写入 profile: agx connect codex --write  (随后用 `AGX_API_KEY=... codex -p agx` 启动)": {
    "en": "Codex CLI (`/model` switching + Responses API tool calling):\n  Zero-config launch:     agx launch codex\n  Persist to profile:     agx connect codex --write  (then run `AGX_API_KEY=... codex -p agx`)",
    "ja": "Codex CLI (`/model` 切替 + Responses API ツール呼び出し):\n  設定不要の一時起動:    agx launch codex\n  プロファイルへ保存:    agx connect codex --write  (その後 `AGX_API_KEY=... codex -p agx` で起動)",
    "ko": "Codex CLI (`/model` 전환 + Responses API 도구 호출):\n  무설정 임시 실행:      agx launch codex\n  프로필 영구 저장:      agx connect codex --write  (이후 `AGX_API_KEY=... codex -p agx` 실행)",
    "es": "Codex CLI (cambio `/model` + llamada de herramientas Responses API):\n  Inicio temporal sin config: agx launch codex\n  Guardar en perfil:          agx connect codex --write  (luego inicia con `AGX_API_KEY=... codex -p agx`)",
    "fr": "Codex CLI (bascule `/model` + appels d'outils Responses API) :\n  Lancement sans config : agx launch codex\n  Écrire dans le profil : agx connect codex --write  (puis lancer `AGX_API_KEY=... codex -p agx`)",
    "de": "Codex CLI (`/model`-Wechsel + Responses-API-Tool-Calling):\n  Temporärer Start:       agx launch codex\n  Im Profil speichern:    agx connect codex --write  (danach mit `AGX_API_KEY=... codex -p agx` starten)"
  },
  "Cookie 检查": {
    "en": "Cookie Check",
    "ja": "Cookie チェック",
    "ko": "Cookie 점검",
    "es": "Comprobación de Cookie",
    "fr": "Vérification des Cookies",
    "de": "Cookie-Prüfung"
  },
  "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (底部模型选择器直选):": {
    "en": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (direct model picker selection):",
    "ja": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (モデルセレクタで直接選択):",
    "ko": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (하단 모델 선택기에서 바로 선택):",
    "es": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (selección directa en el selector de modelos):",
    "fr": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (sélection directe dans le sélecteur de modèles) :",
    "de": "Cursor / Cline / Roo Code / Cherry Studio / Chatbox / LobeChat (Direktauswahl im Modellwähler):"
  },
  "Gemini Agent -> Vertex AI 兼容网关已启动": {
    "en": "Gemini Agent -> Vertex AI-Compatible Gateway Started",
    "ja": "Gemini Agent -> Vertex AI 互換ゲートウェイを起動しました",
    "ko": "Gemini Agent -> Vertex AI 호환 게이트웨이 시작됨",
    "es": "Pasarela compatible Gemini Agent -> Vertex AI iniciada",
    "fr": "Passerelle compatible Gemini Agent -> Vertex AI démarrée",
    "de": "Gemini Agent -> Vertex-AI-kompatibles Gateway gestartet"
  },
  "Gemini Web · 4 Carbon (Deep Think Max) — 切换当前会话走轻量 Subagent 省配额转发": {
    "en": "Gemini Web · 4 Carbon (Deep Think Max) — Switch current chat to lightweight Subagent quota-saving relay",
    "ja": "Gemini Web · 4 Carbon (Deep Think Max) — 現在の会話を軽量 Subagent 省枠転送に切り替え",
    "ko": "Gemini Web · 4 Carbon (Deep Think Max) — 현재 대화를 경량 Subagent 쿼터 절약 전달로 전환",
    "es": "Gemini Web · 4 Carbon (Deep Think Max) — Cambiar sesión actual al reenvío Subagent ligero para ahorrar cuota",
    "fr": "Gemini Web · 4 Carbon (Deep Think Max) — Basculer la session sur le relais Subagent léger économiseur de quota",
    "de": "Gemini Web · 4 Carbon (Deep Think Max) — Aktuelle Sitzung auf kontingentsparendes Subagent-Relay umschalten"
  },
  "Gemini Web · 4 Hydrogen (Fast) — 切换当前会话走轻量 Subagent 省配额转发": {
    "en": "Gemini Web · 4 Hydrogen (Fast) — Switch current chat to lightweight Subagent quota-saving relay",
    "ja": "Gemini Web · 4 Hydrogen (Fast) — 現在の会話を軽量 Subagent 省枠転送に切り替え",
    "ko": "Gemini Web · 4 Hydrogen (Fast) — 현재 대화를 경량 Subagent 쿼터 절약 전달로 전환",
    "es": "Gemini Web · 4 Hydrogen (Fast) — Cambiar sesión actual al reenvío Subagent ligero para ahorrar cuota",
    "fr": "Gemini Web · 4 Hydrogen (Fast) — Basculer la session sur le relais Subagent léger économiseur de quota",
    "de": "Gemini Web · 4 Hydrogen (Fast) — Aktuelle Sitzung auf kontingentsparendes Subagent-Relay umschalten"
  },
  "Gemini Web · 4 Neon (Extra High) — 切换当前会话走轻量 Subagent 省配额转发": {
    "en": "Gemini Web · 4 Neon (Extra High) — Switch current chat to lightweight Subagent quota-saving relay",
    "ja": "Gemini Web · 4 Neon (Extra High) — 現在の会話を軽量 Subagent 省枠転送に切り替え",
    "ko": "Gemini Web · 4 Neon (Extra High) — 현재 대화를 경량 Subagent 쿼터 절약 전달로 전환",
    "es": "Gemini Web · 4 Neon (Extra High) — Cambiar sesión actual al reenvío Subagent ligero para ahorrar cuota",
    "fr": "Gemini Web · 4 Neon (Extra High) — Basculer la session sur le relais Subagent léger économiseur de quota",
    "de": "Gemini Web · 4 Neon (Extra High) — Aktuelle Sitzung auf kontingentsparendes Subagent-Relay umschalten"
  },
  "Gemini Web · 关闭转发 — 退出轻量 Subagent 网页转发模式，恢复当前宿主模型直接回答": {
    "en": "Gemini Web · Disable Relay — Exit lightweight Subagent web forwarding and return to direct host model responses",
    "ja": "Gemini Web · 転送オフ — 軽量 Subagent Web 転送を終了し、ホストモデル直接応答に戻る",
    "ko": "Gemini Web · 전달 끄기 — 경량 Subagent 웹 전달 모드를 종료하고 호스트 모델 직접 응답으로 복귀",
    "es": "Gemini Web · Desactivar reenvío — Salir del modo Subagent ligero y volver al modelo anfitrión",
    "fr": "Gemini Web · Désactiver le relais — Quitter le relais Subagent léger et revenir au modèle hôte",
    "de": "Gemini Web · Relay deaktivieren — Leichtgewichtiges Subagent-Relay beenden und zum Host-Modell zurückkehren"
  },
  "Gemini Web 模型选择器（Subagent 省配额转发）— 弹出单选菜单直选当前账号网页版 Gemini 模型，": {
    "en": "Gemini Web Model Picker (Quota-Saving Subagent Relay) — Open a single-select menu of your account's Gemini Web models,",
    "ja": "Gemini Web モデルセレクタ（Subagent 省枠転送）— 単一選択メニューからアカウントの Web 版 Gemini モデルを選択、",
    "ko": "Gemini Web 모델 선택기(Subagent 쿼터 절약 전달) — 단일 선택 메뉴로 계정의 웹 Gemini 모델을 바로 선택하거나,",
    "es": "Selector de modelos Gemini Web (reenvío Subagent ligero) — Abre un menú para elegir el modelo Gemini Web de tu cuenta,",
    "fr": "Sélecteur de modèles Gemini Web (relais Subagent économe) — Ouvre un menu pour choisir un modèle Gemini Web du compte,",
    "de": "Gemini-Web-Modellauswahl (kontingentsparendes Subagent-Relay) — Öffnet ein Auswahlmenü der Gemini-Web-Modelle Ihres Kontos,"
  },
  "Gemini Web 转发子代理": {
    "en": "Gemini Web Relay Subagent",
    "ja": "Gemini Web 転送サブエージェント",
    "ko": "Gemini Web 전달 서브에이전트",
    "es": "Subagente de reenvío Gemini Web",
    "fr": "Sous-agent de relais Gemini Web",
    "de": "Gemini-Web-Relay-Subagent"
  },
  "HTTP 状态:": {
    "en": "HTTP status:",
    "ja": "HTTP ステータス:",
    "ko": "HTTP 상태:",
    "es": "Estado HTTP:",
    "fr": "Statut HTTP :",
    "de": "HTTP-Status:"
  },
  "If the user also included a question/task after the model or command, delegate the turn to `invoke_subagent(TypeName=\"gemini-web\", Model=\"flash_lite\", Role=\"Gemini Web 转发子代理\", Prompt=...)` passing `host_session_key`.": {
    "en": "If the user also included a question/task after the model or command, delegate the turn to `invoke_subagent(TypeName=\"gemini-web\", Model=\"flash_lite\", Role=\"Gemini Web Relay Subagent\", Prompt=...)` passing `host_session_key`."
  },
  "Immediately present a clean single-select model menu to the user via `ask_question` (`is_multi_select=False`, question: `\"选择当前对话要使用的 Gemini 网页版模型（经轻量 flash_lite Subagent 转发，不耗主模型轮询配额）：\"`):": {
    "en": "Immediately present a clean single-select model menu to the user via `ask_question` (`is_multi_select=False`, question: `\"Select the Gemini Web model for this conversation (forwarded via lightweight flash_lite Subagent without burning primary quota):\"`):"
  },
  "Key 格式: vertex(AQ.xxx) / aiza(AIzaSy...)": {
    "en": "Key format: vertex (AQ.xxx) / aiza (AIzaSy...)",
    "ja": "キー形式: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "ko": "키 형식: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "es": "Formato de clave: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "fr": "Format de clé : vertex(AQ.xxx) / aiza(AIzaSy...)",
    "de": "Key-Format: vertex(AQ.xxx) / aiza(AIzaSy...)"
  },
  "Key 风格: vertex(AQ.xxx) / aiza(AIzaSy...)": {
    "en": "Key style: vertex (AQ.xxx) / aiza (AIzaSy...)",
    "ja": "キースタイル: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "ko": "키 스타일: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "es": "Estilo de clave: vertex(AQ.xxx) / aiza(AIzaSy...)",
    "fr": "Style de clé : vertex(AQ.xxx) / aiza(AIzaSy...)",
    "de": "Key-Stil: vertex(AQ.xxx) / aiza(AIzaSy...)"
  },
  "MCP 工具能力位": {
    "en": "MCP tool capability bits"
  },
  "Node.js 官方 @google/genai SDK (Vertex AI 模式):": {
    "en": "Official Node.js @google/genai SDK (Vertex AI mode):",
    "ja": "Node.js 公式 @google/genai SDK (Vertex AI モード):",
    "ko": "Node.js 공식 @google/genai SDK (Vertex AI 모드):",
    "es": "SDK oficial de Node.js @google/genai (modo Vertex AI):",
    "fr": "SDK officiel Node.js @google/genai (mode Vertex AI) :",
    "de": "Offizielles Node.js @google/genai SDK (Vertex-AI-Modus):"
  },
  "OpenAI 兼容接口 (Cursor / Cherry Studio / OpenCode / Codex `/model` 直选 - curl):": {
    "en": "OpenAI-compatible API (Cursor / Cherry Studio / OpenCode / Codex `/model` direct selection - curl):",
    "ja": "OpenAI 互換 API (Cursor / Cherry Studio / OpenCode / Codex `/model` 直接選択 - curl):",
    "ko": "OpenAI 호환 API (Cursor / Cherry Studio / OpenCode / Codex `/model` 직접 선택 - curl):",
    "es": "API compatible con OpenAI (selección `/model` en Cursor / Cherry Studio / OpenCode / Codex - curl):",
    "fr": "API compatible OpenAI (sélection `/model` dans Cursor / Cherry Studio / OpenCode / Codex - curl) :",
    "de": "OpenAI-kompatible API (Cursor / Cherry Studio / OpenCode / Codex `/model`-Auswahl - curl):"
  },
  "OpenCode (`/models` 菜单与现有提供商并排热切):": {
    "en": "OpenCode (`/models` menu side-by-side hot-switching alongside existing providers):",
    "ja": "OpenCode (`/models` メニューで既存プロバイダと並べて即時切替):",
    "ko": "OpenCode (`/models` 메뉴에서 기존 제공자와 나란히 즉시 전환):",
    "es": "OpenCode (cambio en caliente junto a proveedores existentes en `/models`):",
    "fr": "OpenCode (bascule à chaud aux côtés des fournisseurs existants dans `/models`) :",
    "de": "OpenCode (`/models`-Menü parallel zu bestehenden Anbietern umschalten):"
  },
  "Oxygen Steering 复用 (BGb)": {
    "en": "Oxygen Steering reuse (BGb)"
  },
  "Oxygen 后端路由 (KGb)": {
    "en": "Oxygen backend routing (KGb)"
  },
  "Python 官方 google-genai SDK (Vertex AI 模式):": {
    "en": "Official Python google-genai SDK (Vertex AI mode):",
    "ja": "Python 公式 google-genai SDK (Vertex AI モード):",
    "ko": "Python 공식 google-genai SDK (Vertex AI 모드):",
    "es": "SDK oficial de Python google-genai (modo Vertex AI):",
    "fr": "SDK officiel Python google-genai (mode Vertex AI) :",
    "de": "Offizielles Python google-genai SDK (Vertex-AI-Modus):"
  },
  "SAPISID 或 __Secure-3PAPISID": {
    "en": "SAPISID or __Secure-3PAPISID"
  },
  "SSE 流开关 (Lme)": {
    "en": "SSE stream switch (Lme)"
  },
  "Shell 环境变量 (source": {
    "en": "Shell environment variables (source"
  },
  "TUI 交互命令与快捷键": {
    "en": "TUI Slash Commands & Keyboard Shortcuts",
    "ja": "TUI コマンド＆ショートカット一覧",
    "ko": "TUI 명령 및 단축키 안내",
    "es": "Comandos interactivos y atajos de TUI",
    "fr": "Commandes interactives et raccourcis TUI",
    "de": "TUI-Befehle & Tastenkürzel"
  },
  "Tailscale Funnel 公网 HTTPS 端口（默认 443）": {
    "en": "Tailscale Funnel public HTTPS port (default: 443)",
    "ja": "Tailscale Funnel 公開 HTTPS ポート（既定: 443）",
    "ko": "Tailscale Funnel 공인 HTTPS 포트 (기본값: 443)",
    "es": "Puerto HTTPS público de Tailscale Funnel (predeterminado: 443)",
    "fr": "Port HTTPS public Tailscale Funnel (par défaut : 443)",
    "de": "Öffentlicher HTTPS-Port für Tailscale Funnel (Standard: 443)"
  },
  "Tailscale Funnel 受控暴露命令（按需执行，平时不用随时 off）": {
    "en": "Tailscale Funnel controlled exposure commands (run on demand; turn off anytime when idle)",
    "ja": "Tailscale Funnel 制御公開コマンド（必要時のみ実行、不要時はいつでも off 可能）",
    "ko": "Tailscale Funnel 제어형 노출 명령 (필요 시 실행, 평소에는 언제든 off 가능)",
    "es": "Comandos de exposición controlada Tailscale Funnel (ejecutar bajo demanda; apagar cuando no se use)",
    "fr": "Commandes d'exposition contrôlée Tailscale Funnel (à la demande ; désactivez à tout moment)",
    "de": "Kontrollierte Tailscale-Funnel-Freigabebefehle (bei Bedarf starten, jederzeit per `off` beenden)"
  },
  "Tailscale Funnel 受控路径挂载（独立子路径映射，不影响本机其他端口服务）:": {
    "en": "Tailscale Funnel controlled path mount (isolated subpath mapping without affecting other local services):",
    "ja": "Tailscale Funnel 制御パスマウント（独立サブパス公開、他のローカルサービスに影響なし）:",
    "ko": "Tailscale Funnel 제어 경로 마운트 (독립 하위 경로 매핑, 다른 로컬 서비스에 영향 없음):",
    "es": "Montaje de ruta controlada en Tailscale Funnel (subruta aislada sin afectar otros servicios locales):",
    "fr": "Montage de sous-chemin contrôlé Tailscale Funnel (isolé sans impacter les autres services locaux) :",
    "de": "Kontrollierte Tailscale-Funnel-Pfadfreigabe (isolierter Unterpfad ohne Einfluss auf andere lokale Dienste):"
  },
  "Vertex AI Express Mode (非流式 JSON - curl):": {
    "en": "Vertex AI Express Mode (non-streaming JSON - curl):",
    "ja": "Vertex AI Express Mode (非ストリーミング JSON - curl):",
    "ko": "Vertex AI Express Mode (비스트리밍 JSON - curl):",
    "es": "Vertex AI Express Mode (JSON sin streaming - curl):",
    "fr": "Vertex AI Express Mode (JSON non-streaming - curl) :",
    "de": "Vertex AI Express Mode (nicht-streamendes JSON - curl):"
  },
  "Vertex AI REST (Project/Location 流式 SSE - curl):": {
    "en": "Vertex AI REST (Project/Location streaming SSE - curl):",
    "ja": "Vertex AI REST (Project/Location ストリーミング SSE - curl):",
    "ko": "Vertex AI REST (Project/Location 스트리밍 SSE - curl):",
    "es": "Vertex AI REST (SSE en streaming con Project/Location - curl):",
    "fr": "Vertex AI REST (SSE en streaming Project/Location - curl) :",
    "de": "Vertex AI REST (Project/Location-Streaming-SSE - curl):"
  },
  "Vertex AI 兼容网关已停止。": {
    "en": "Vertex AI-compatible gateway stopped.",
    "ja": "Vertex AI 互換ゲートウェイを停止しました。",
    "ko": "Vertex AI 호환 게이트웨이가 중지되었습니다.",
    "es": "Pasarela compatible con Vertex AI detenida.",
    "fr": "Passerelle compatible Vertex AI arrêtée.",
    "de": "Vertex-AI-kompatibles Gateway gestoppt."
  },
  "Vertex AI 兼容网关状态": {
    "en": "Vertex AI-Compatible Gateway Status",
    "ja": "Vertex AI 互換ゲートウェイの状態",
    "ko": "Vertex AI 호환 게이트웨이 상태",
    "es": "Estado de la pasarela compatible con Vertex AI",
    "fr": "État de la passerelle compatible Vertex AI",
    "de": "Status des Vertex-AI-kompatiblen Gateways"
  },
  "Vertex AI 兼容网关调用示例": {
    "en": "Vertex AI-Compatible Gateway Usage Examples",
    "ja": "Vertex AI 互換ゲートウェイ呼び出し例",
    "ko": "Vertex AI 호환 게이트웨이 호출 예제",
    "es": "Ejemplos de uso de la pasarela compatible con Vertex AI",
    "fr": "Exemples d'appel de la passerelle compatible Vertex AI",
    "de": "Aufrufbeispiele für das Vertex-AI-kompatible Gateway"
  },
  "Vertex AI 兼容网关配置已生成": {
    "en": "Vertex AI-Compatible Gateway Configuration Generated",
    "ja": "Vertex AI 互換ゲートウェイ設定を生成しました",
    "ko": "Vertex AI 호환 게이트웨이 설정 생성 완료",
    "es": "Configuración de pasarela compatible con Vertex AI generada",
    "fr": "Configuration de la passerelle compatible Vertex AI générée",
    "de": "Konfiguration für Vertex-AI-kompatibles Gateway erstellt"
  },
  "Vertex AI 网关已停止": {
    "en": "Vertex AI gateway stopped",
    "ja": "Vertex AI ゲートウェイを停止しました",
    "ko": "Vertex AI 게이트웨이 중지됨",
    "es": "Pasarela Vertex AI detenida",
    "fr": "Passerelle Vertex AI arrêtée",
    "de": "Vertex-AI-Gateway gestoppt"
  },
  "Vertex AI 网关控制（start/stop/status/key/rotate/snippet/copy）": {
    "en": "Vertex AI gateway control (start/stop/status/key/rotate/snippet/copy)",
    "ja": "Vertex AI ゲートウェイ制御（start/stop/status/key/rotate/snippet/copy）",
    "ko": "Vertex AI 게이트웨이 제어 (start/stop/status/key/rotate/snippet/copy)",
    "es": "Control de pasarela Vertex AI (start/stop/status/key/rotate/snippet/copy)",
    "fr": "Contrôle de la passerelle Vertex AI (start/stop/status/key/rotate/snippet/copy)",
    "de": "Vertex-AI-Gateway-Steuerung (start/stop/status/key/rotate/snippet/copy)"
  },
  "Vertex AI 网关控制（start/stop/status/key/snippet/copy）": {
    "en": "Vertex AI gateway control (start/stop/status/key/snippet/copy)",
    "ja": "Vertex AI ゲートウェイ制御（start/stop/status/key/snippet/copy）",
    "ko": "Vertex AI 게이트웨이 제어 (start/stop/status/key/snippet/copy)",
    "es": "Control de pasarela Vertex AI (start/stop/status/key/snippet/copy)",
    "fr": "Contrôle de la passerelle Vertex AI (start/stop/status/key/snippet/copy)",
    "de": "Vertex-AI-Gateway-Steuerung (start/stop/status/key/snippet/copy)"
  },
  "Vertex 端点:": {
    "en": "Vertex Endpoint:",
    "ja": "Vertex エンドポイント:",
    "ko": "Vertex 엔드포인트:",
    "es": "Endpoint Vertex:",
    "fr": "Point d'accès Vertex :",
    "de": "Vertex-Endpunkt:"
  },
  "Vertex 网关已停止": {
    "en": "Vertex gateway stopped",
    "ja": "Vertex ゲートウェイ停止",
    "ko": "Vertex 게이트웨이 중지됨",
    "es": "Pasarela Vertex detenida",
    "fr": "Passerelle Vertex arrêtée",
    "de": "Vertex-Gateway gestoppt"
  },
  "WebChannel 握手失败，响应摘要:": {
    "en": "WebChannel handshake failed; response summary:"
  },
  "WebChannel 未捕获到有效事件载荷": {
    "en": "WebChannel did not receive any valid event payload"
  },
  "WebChannel 流式连接": {
    "en": "WebChannel stream"
  },
  "[0] 其他（自定义输入）": {
    "en": "[0] Other (custom input)",
    "ja": "[0] その他（自由入力）",
    "ko": "[0] 기타 (직접 입력)",
    "es": "[0] Otro (entrada personalizada)",
    "fr": "[0] Autre (saisie libre)",
    "de": "[0] Sonstiges (eigene Eingabe)"
  },
  "[单选]": {
    "en": "[Single-select]",
    "ja": "[単一選択]",
    "ko": "[단일 선택]",
    "es": "[Selección única]",
    "fr": "[Choix unique]",
    "de": "[Einzelauswahl]"
  },
  " [单选]": {
    "en": " [Single-select]",
    "ja": " [単一選択]",
    "ko": " [단일 선택]",
    "es": " [Selección única]",
    "fr": " [Choix unique]",
    "de": " [Einzelauswahl]"
  },
  "[多选]": {
    "en": "[Multi-select]",
    "ja": "[複数選択]",
    "ko": "[복수 선택]",
    "es": "[Selección múltiple]",
    "fr": "[Choix multiple]",
    "de": "[Mehrfachauswahl]"
  },
  " [多选]": {
    "en": " [Multi-select]",
    "ja": " [複数選択]",
    "ko": " [복수 선택]",
    "es": " [Selección múltiple]",
    "fr": " [Choix multiple]",
    "de": " [Mehrfachauswahl]"
  },
  "[提示] 本地尚无上次会话记录，本次将开启新会话。": {
    "en": "[Info] No previous local session found; starting a new session.",
    "ja": "[案内] 前回のローカルセッション記録がないため、新規セッションを開始します。",
    "ko": "[안내] 이전 로컬 세션 기록이 없어 새 세션을 시작합니다.",
    "es": "[Aviso] No hay sesión local previa; iniciando una nueva sesión.",
    "fr": "[Info] Aucune session locale précédente ; démarrage d'une nouvelle session.",
    "de": "[Hinweis] Keine vorherige lokale Sitzung gefunden; neue Sitzung wird gestartet."
  },
  "[提示] 检测到 XSRF 令牌已过期，正在自动刷新并重试一次...": {
    "en": "[Info] Expired XSRF token detected; auto-refreshing and retrying once...",
    "ja": "[案内] XSRF トークンの期限切れを検出しました。自動更新して再試行します...",
    "ko": "[안내] 만료된 XSRF 토큰 감지됨; 자동 갱신 후 1회 재시도 중...",
    "es": "[Aviso] Token XSRF caducado detectado; actualizando y reintentando...",
    "fr": "[Info] Jeton XSRF expiré détecté ; actualisation auto et nouvel essai...",
    "de": "[Hinweis] Abgelaufenes XSRF-Token erkannt; wird automatisch erneuert und erneut versucht..."
  },
  "[置顶]": {
    "en": "[Pinned]",
    "ja": "[ピン留め]",
    "ko": "[고정됨]",
    "es": "[Fijado]",
    "fr": "[Épinglé]",
    "de": "[Angeheftet]"
  },
  " [置顶]": {
    "en": " [Pinned]",
    "ja": " [ピン留め]",
    "ko": " [고정됨]",
    "es": " [Fijado]",
    "fr": " [Épinglé]",
    "de": " [Angeheftet]"
  },
  "[自动续期] 已从本机 Chrome 刷新最新会话 Cookie，正在自动重试...": {
    "en": "[Auto-Renew] Refreshed latest session cookies from local Chrome; retrying automatically...",
    "ja": "[自動更新] ローカル Chrome から最新のセッション Cookie を更新しました。自動再試行中...",
    "ko": "[자동 갱신] 로컬 Chrome에서 최신 세션 Cookie를 갱신했습니다. 자동 재시도 중...",
    "es": "[Autorrenovación] Cookies de sesión actualizadas desde Chrome local; reintentando...",
    "fr": "[Renouvellement auto] Cookies de session actualisés depuis Chrome local ; nouvel essai...",
    "de": "[Auto-Erneuerung] Aktuelle Sitzungs-Cookies aus lokalem Chrome geladen; automatischer Neuversuch..."
  },
  "__Secure-3PAPISID (回退)": {
    "en": "__Secure-3PAPISID (fallback)"
  },
  "`\"Gemini Web · Auto (网页自动路由) — Subagent 省配额转发\"` -> `model=\"auto\", effort=\"auto\", relay_enabled=True`": {
    "en": "`\"Gemini Web · Auto (Web auto-routing) — Quota-saving Subagent relay\"` -> `model=\"auto\", effort=\"auto\", relay_enabled=True`"
  },
  "`\"关闭 Gemini Web 转发（恢复宿主当前模型直答）\"` -> `relay_enabled=False`": {
    "en": "`\"Disable Gemini Web relay (return to direct host model)\"` -> `relay_enabled=False`"
  },
  "`/gemini-web-off`          关闭 Subagent 转发，恢复宿主原有模型直接回答": {
    "en": "`/gemini-web-off`          Disable Subagent relay and return to the host model",
    "ja": "`/gemini-web-off`          Subagent 転送をオフにし、ホストモデル直接応答に戻す",
    "ko": "`/gemini-web-off`          Subagent 전달을 끄고 호스트 기본 모델 직접 응답으로 복귀",
    "es": "`/gemini-web-off`          Desactivar reenvío Subagent y volver al modelo anfitrión",
    "fr": "`/gemini-web-off`          Désactiver le relais Subagent et revenir au modèle hôte",
    "de": "`/gemini-web-off`          Subagent-Relay ausschalten und zum Host-Modell zurückkehren"
  },
  "`/gemini-web`              弹出交互单选菜单，上下键点选网页版模型或关闭转发": {
    "en": "`/gemini-web`              Open interactive menu to pick a Gemini Web model or disable forwarding",
    "ja": "`/gemini-web`              対話メニューを開き、上下キーで Web 版モデル選択または転送オフ",
    "ko": "`/gemini-web`              대화형 단일 선택 메뉴를 열어 웹 모델 선택 또는 전달 끄기",
    "es": "`/gemini-web`              Abrir menú interactivo para elegir modelo Gemini Web o apagar reenvío",
    "fr": "`/gemini-web`              Ouvrir le menu interactif pour choisir un modèle Web ou couper le relais",
    "de": "`/gemini-web`              Interaktives Auswahlmenü für Gemini-Web-Modelle oder Relay-Deaktivierung öffnen"
  },
  "`auth.authuser` 仅支持 `auto` 或非负整数（如 0, 1, 2）": {
    "en": "`auth.authuser` only accepts `auto` or a non-negative integer (e.g. 0, 1, 2)",
    "ja": "`auth.authuser` は `auto` または非負整数（例: 0, 1, 2）のみ指定可能です",
    "ko": "`auth.authuser`는 `auto` 또는 음이 아닌 정수(예: 0, 1, 2)만 지원합니다",
    "es": "`auth.authuser` solo admite `auto` o un entero no negativo (ej. 0, 1, 2)",
    "fr": "`auth.authuser` n'accepte que `auto` ou un entier non négatif (ex. 0, 1, 2)",
    "de": "`auth.authuser` unterstützt nur `auto` oder eine nichtnegative Ganzzahl (z. B. 0, 1, 2)"
  },
  "`auth.page_path` 仅支持: auto, /agent, /app": {
    "en": "`auth.page_path` only supports: auto, /agent, /app"
  },
  "`defaults.feature_mode` 仅支持: auto, remy, janus, vesper, chat": {
    "en": "`defaults.feature_mode` only supports: auto, remy, janus, vesper, chat"
  },
  "`defaults.mode` 仅支持: http, webchannel": {
    "en": "`defaults.mode` only supports: http, webchannel"
  },
  "`questionnaire_answers` 必须是非空字符串数组。": {
    "en": "`questionnaire_answers` must be a non-empty array of strings."
  },
  "`transport` 仅支持 'http' 或 'webchannel'。": {
    "en": "`transport` only supports 'http' or 'webchannel'."
  },
  "`关闭 Gemini Web 转发（切回宿主模型）` -> `relay_enabled=False`": {
    "en": "`Disable Gemini Web relay (return to host model)` -> `relay_enabled=False`"
  },
  "agx Gemini Web Subagent 转发器状态": {
    "en": "agx Gemini Web Subagent Relay Status",
    "ja": "agx Gemini Web Subagent 転送ステータス",
    "ko": "agx Gemini Web Subagent 전달기 상태",
    "es": "Estado del reenviador Subagent Gemini Web de agx",
    "fr": "État du relais Subagent Gemini Web agx",
    "de": "agx Gemini-Web-Subagent-Relay-Status"
  },
  "agx config set auth.authuser 1                   # 绑定多账号 /u/1 槽位": {
    "en": "agx config set auth.authuser 1                   # Bind multi-account /u/1 slot",
    "ja": "agx config set auth.authuser 1                   # マルチアカウント /u/1 スロットを固定",
    "ko": "agx config set auth.authuser 1                   # 다중 계정 /u/1 슬롯 바인딩",
    "es": "agx config set auth.authuser 1                   # Vincular ranura multicuenta /u/1",
    "fr": "agx config set auth.authuser 1                   # Associer le compte /u/1",
    "de": "agx config set auth.authuser 1                   # Multikonto-Slot /u/1 binden"
  },
  "agx config set auth.browser auto                 # 自动扫描 Chrome/Arc/Brave/Edge 登录态": {
    "en": "agx config set auth.browser auto                 # Auto-scan Chrome/Arc/Brave/Edge login sessions",
    "ja": "agx config set auth.browser auto                 # Chrome/Arc/Brave/Edge のログイン状態を自動検出",
    "ko": "agx config set auth.browser auto                 # Chrome/Arc/Brave/Edge 로그인 세션 자동 스캔",
    "es": "agx config set auth.browser auto                 # Detectar automáticamente sesión en Chrome/Arc/Brave/Edge",
    "fr": "agx config set auth.browser auto                 # Scanner automatiquement la session Chrome/Arc/Brave/Edge",
    "de": "agx config set auth.browser auto                 # Chrome/Arc/Brave/Edge-Sitzung automatisch erkennen"
  },
  "agx config set defaults.model auto-best          # 按账号订阅自动匹配最高可用模型 (Ultra->Pro->Fast)": {
    "en": "agx config set defaults.model auto-best          # Auto-pick highest tier model for account (Ultra->Pro->Fast)",
    "ja": "agx config set defaults.model auto-best          # 契約ティアに応じ最上位モデルを自動選択 (Ultra->Pro->Fast)",
    "ko": "agx config set defaults.model auto-best          # 계정 구독 등급별 최상위 모델 자동 매칭 (Ultra->Pro->Fast)",
    "es": "agx config set defaults.model auto-best          # Elegir automáticamente el mejor modelo de la cuenta (Ultra->Pro->Fast)",
    "fr": "agx config set defaults.model auto-best          # Choisir automatiquement le meilleur modèle du compte (Ultra->Pro->Fast)",
    "de": "agx config set defaults.model auto-best          # Bestes verfügbares Kontomodell automatisch wählen (Ultra->Pro->Fast)"
  },
  "agx config set network.proxy http://127.0.0.1:7890 # 为 CLI 与 GUI MCP 子进程统一配置代理": {
    "en": "agx config set network.proxy http://127.0.0.1:7890 # Unified proxy for CLI & GUI MCP subprocesses",
    "ja": "agx config set network.proxy http://127.0.0.1:7890 # CLI と GUI MCP サブプロセス共通のプロキシ設定",
    "ko": "agx config set network.proxy http://127.0.0.1:7890 # CLI 및 GUI MCP 하위 프로세스 통합 프록시 설정",
    "es": "agx config set network.proxy http://127.0.0.1:7890 # Configurar proxy unificado para CLI y subprocesos MCP",
    "fr": "agx config set network.proxy http://127.0.0.1:7890 # Configurer un proxy unifié pour CLI et sous-processus MCP",
    "de": "agx config set network.proxy http://127.0.0.1:7890 # Einheitlicher Proxy für CLI & GUI-MCP-Subprozesse"
  },
  "agx 加固型远程 HTTP MCP 网关状态": {
    "en": "agx Hardened Remote HTTP MCP Gateway Status",
    "ja": "agx 強化型リモート HTTP MCP ゲートウェイの状態",
    "ko": "agx 보안 강화 원격 HTTP MCP 게이트웨이 상태",
    "es": "Estado de la pasarela remota blindada HTTP MCP de agx",
    "fr": "État de la passerelle distante durcie HTTP MCP agx",
    "de": "Status des gehärteten Remote-HTTP-MCP-Gateways von agx"
  },
  "agx 本地状态": {
    "en": "agx Local Status",
    "ja": "agx ローカルステータス",
    "ko": "agx 로컬 상태",
    "es": "Estado local de agx",
    "fr": "État local agx",
    "de": "agx Lokaler Status"
  },
  "agx 界面语言设置 (CLI / TUI / MCP / 插件下拉菜单)": {
    "en": "agx UI Language Settings (CLI / TUI / MCP / Plugin Dropdowns)",
    "ja": "agx 表示言語設定 (CLI / TUI / MCP / プラグインドロップダウン)",
    "ko": "agx 인터페이스 언어 설정 (CLI / TUI / MCP / 플러그인 드롭다운)",
    "es": "Idioma de la interfaz de agx (CLI / TUI / MCP / Menús de plugins)",
    "fr": "Langue de l'interface agx (CLI / TUI / MCP / Menus d'extensions)",
    "de": "agx-Oberflächensprache (CLI / TUI / MCP / Plugin-Auswahlmenüs)"
  },
  "agx 登录配置同步报告": {
    "en": "agx Login & Configuration Sync Report",
    "ja": "agx ログイン・設定同期レポート",
    "ko": "agx 로그인 및 설정 동기화 보고서",
    "es": "Informe de sincronización de sesión y configuración de agx",
    "fr": "Rapport de synchronisation de connexion et configuration agx",
    "de": "agx Login- & Konfigurations-Synchronisationsbericht"
  },
  "agx 终端客户端（支持 Claude Code 风格连续交互、Thinking 流式、彩色排版与模型切换）": {
    "en": "agx Terminal Client (interactive TUI/REPL, live Thinking streams, rich formatting, model switching & MCP/Vertex gateways)",
    "ja": "agx ターミナルクライアント（対話型 TUI/REPL・リアルタイム思考ストリーム・カラー整形・モデル切替・MCP/Vertex ゲートウェイ）",
    "ko": "agx 터미널 클라이언트 (대화형 TUI/REPL, 실시간 Thinking 스트리밍, 컬러 포맷팅 및 모델 전환)",
    "es": "Cliente de terminal agx (TUI/REPL interactivo, flujo Thinking en vivo, formato en color y cambio de modelo)",
    "fr": "Client terminal agx (TUI/REPL interactif, flux Thinking en direct, mise en forme couleur et sélection de modèle)",
    "de": "agx Terminal-Client (interaktives TUI/REPL, Live-Thinking-Stream, Farbformatierung & Modellwechsel)"
  },
  "cmd(打印命令) / status / on / off": {
    "en": "cmd (print commands) / status / on / off",
    "ja": "cmd(コマンド表示) / status / on / off",
    "ko": "cmd(명령 출력) / status / on / off",
    "es": "cmd(mostrar comandos) / status / on / off",
    "fr": "cmd(afficher commandes) / status / on / off",
    "de": "cmd(Befehle anzeigen) / status / on / off"
  },
  "contents=\"帮我写一个快速排序\",": {
    "en": "contents=\"Write a quicksort implementation\","
  },
  "create 时指定 Key 名称": {
    "en": "Key label when using `create`",
    "ja": "create 時のキー名",
    "ko": "create 시 키 이름 지정",
    "es": "Nombre de la clave al usar `create`",
    "fr": "Nom de la clé lors de `create`",
    "de": "Key-Name bei `create`"
  },
  "create 时指定自定义 Key": {
    "en": "Custom key string when using `create`",
    "ja": "create 時のカスタムキー値",
    "ko": "create 시 사용자 지정 키 값",
    "es": "Clave personalizada al usar `create`",
    "fr": "Clé personnalisée lors de `create`",
    "de": "Benutzerdefinierter Key bei `create`"
  },
  "description: \"Gemini Web · 关闭转发 — 恢复宿主模型直接回答\"": {
    "en": "description: \"Gemini Web · Disable Relay — Return to direct host model responses\""
  },
  "description: \"Gemini Web 模型选择器（经轻量 Haiku Subagent 省配额转发）\"": {
    "en": "description: \"Gemini Web Model Picker (quota-saving relay via lightweight Haiku Subagent)\""
  },
  "list 时显示完整明文 Key": {
    "en": "Show unmasked plaintext keys in `list`",
    "ja": "list 時に平文キー全体を表示",
    "ko": "list 실행 시 전체 평문 키 표시",
    "es": "Mostrar claves completas sin máscara en `list`",
    "fr": "Afficher les clés complètes en clair dans `list`",
    "de": "Vollständige Klartext-Keys bei `list` anzeigen"
  },
  "revoke 时指定 Key ID、名称或前缀": {
    "en": "Key ID, name, or prefix to revoke",
    "ja": "revoke 対象のキー ID・名前・プレフィックス",
    "ko": "revoke 시 폐기할 키 ID, 이름 또는 접두사",
    "es": "ID, nombre o prefijo de la clave a revocar",
    "fr": "ID, nom ou préfixe de la clé à révoquer",
    "de": "Zu widerrufende Key-ID, Name oder Präfix"
  },
  "rotate 时保留旧 Key 不吊销": {
    "en": "Keep previous key active when rotating",
    "ja": "rotate 時に旧キーを失効させず保持",
    "ko": "rotate 시 이전 키를 폐기하지 않고 유지",
    "es": "Conservar la clave anterior activa al rotar",
    "fr": "Conserver l'ancienne clé active lors de la rotation",
    "de": "Alten Key beim Rotieren aktiv lassen"
  },
  "scope 仅支持 'readonly' 或 'full'。": {
    "en": "`scope` only supports 'readonly' or 'full'."
  },
  "window.WIZ_global_data 不是合法的 JSON 对象": {
    "en": "window.WIZ_global_data is not a valid JSON object"
  },
  "· n 加载更多": {
    "en": "· n load more",
    "ja": "· n さらに読み込む",
    "ko": "· n 더 불러오기",
    "es": "· n cargar más",
    "fr": "· n charger plus",
    "de": "· n mehr laden"
  },
  " · n 加载更多": {
    "en": " · n load more",
    "ja": " · n さらに読み込む",
    "ko": " · n 더 불러오기",
    "es": " · n cargar más",
    "fr": " · n charger plus",
    "de": " · n mehr laden"
  },
  "· 使用自适应默认": {
    "en": "· using adaptive defaults",
    "ja": "· 自動適応デフォルト使用中",
    "ko": "· 적응형 기본값 사용 중",
    "es": "· usando valores adaptativos por defecto",
    "fr": "· valeurs adaptatives par défaut actives",
    "de": "· adaptive Standardwerte aktiv"
  },
  " · 使用自适应默认": {
    "en": " · using adaptive defaults",
    "ja": " · 自動適応デフォルト使用中",
    "ko": " · 적응형 기본값 사용 중",
    "es": " · usando valores adaptativos por defecto",
    "fr": " · valeurs adaptatives par défaut actives",
    "de": " · adaptive Standardwerte aktiv"
  },
  "· 已存在": {
    "en": "· exists",
    "ja": "· 作成済み",
    "ko": "· 존재함",
    "es": "· existente",
    "fr": "· existant",
    "de": "· vorhanden"
  },
  " · 已存在": {
    "en": " · exists",
    "ja": " · 作成済み",
    "ko": " · 존재함",
    "es": " · existente",
    "fr": " · existant",
    "de": " · vorhanden"
  },
  "↑/↓ 或 1-9 选择 · Enter 直接发送 · Esc 收起": {
    "en": "↑/↓ or 1-9 select · Enter send · Esc dismiss",
    "ja": "↑/↓ または 1-9 選択 · Enter 送信 · Esc 閉じる",
    "ko": "↑/↓ 또는 1-9 선택 · Enter 바로 전송 · Esc 닫기",
    "es": "↑/↓ o 1-9 elegir · Enter enviar · Esc cerrar",
    "fr": "↑/↓ ou 1-9 choisir · Entrée envoyer · Échap fermer",
    "de": "↑/↓ oder 1-9 wählen · Enter senden · Esc schließen"
  },
  "↑/↓ 选择 · Enter 确认 · ←/→/Tab 切题 · 1-9 快选 · Esc 收起": {
    "en": "↑/↓ select · Enter confirm · ←/→/Tab switch question · 1-9 quick-pick · Esc dismiss",
    "ja": "↑/↓ 選択 · Enter 確定 · ←/→/Tab 設問切替 · 1-9 即選択 · Esc 閉じる",
    "ko": "↑/↓ 선택 · Enter 확인 · ←/→/Tab 문항 이동 · 1-9 빠른 선택 · Esc 닫기",
    "es": "↑/↓ elegir · Enter confirmar · ←/→/Tab cambiar pregunta · 1-9 rápido · Esc cerrar",
    "fr": "↑/↓ choisir · Entrée valider · ←/→/Tab question suiv. · 1-9 rapide · Échap fermer",
    "de": "↑/↓ wählen · Enter bestätigen · ←/→/Tab Frage wechseln · 1-9 Schnellwahl · Esc schließen"
  },
  "↑/↓ 选择 · 直接在下方打字实时搜索标题 · Enter 加载并续聊 · Esc 清空/关闭": {
    "en": "↑/↓ select · type below to filter titles live · Enter load & resume · Esc clear/close",
    "ja": "↑/↓ 選択 · 下欄に入力してタイトル検索 · Enter 読込・再開 · Esc クリア/閉じる",
    "ko": "↑/↓ 선택 · 아래에 입력해 제목 실시간 검색 · Enter 불러오기 및 이어하기 · Esc 지우기/닫기",
    "es": "↑/↓ elegir · escribe abajo para filtrar títulos · Enter cargar y continuar · Esc limpiar/cerrar",
    "fr": "↑/↓ choisir · tapez ci-dessous pour filtrer · Entrée charger et reprendre · Échap effacer/fermer",
    "de": "↑/↓ wählen · unten tippen zum Live-Filtern · Enter laden & fortsetzen · Esc löschen/schließen"
  },
  "⊘ 已中断 ·": {
    "en": "⊘ Interrupted ·",
    "ja": "⊘ 中断済み ·",
    "ko": "⊘ 중단됨 ·",
    "es": "⊘ Interrumpido ·",
    "fr": "⊘ Interrompu ·",
    "de": "⊘ Unterbrochen ·"
  },
  "⊘ 已中断当前生成（会话上下文保留，可继续提问）": {
    "en": "⊘ Generation interrupted (session context preserved; you can continue asking)",
    "ja": "⊘ 生成を中断しました（セッション文脈は保持されており、そのまま質問を続けられます）",
    "ko": "⊘ 현재 생성을 중단했습니다 (세션 컨텍스트는 유지되며 계속 질문할 수 있습니다)",
    "es": "⊘ Generación interrumpida (el contexto de la sesión se conserva; puedes seguir preguntando)",
    "fr": "⊘ Génération interrompue (contexte de session conservé ; vous pouvez continuer)",
    "de": "⊘ Generierung abgebrochen (Sitzungskontext bleibt erhalten; Sie können weiterfragen)"
  },
  "⌕ 输入关键字过滤网页历史会话": {
    "en": "⌕ Type keywords to filter Gemini Web history",
    "ja": "⌕ キーワードを入力して Web 履歴を絞り込み",
    "ko": "⌕ 키워드를 입력해 웹 대화 기록 필터링",
    "es": "⌕ Escribe palabras clave para filtrar el historial web",
    "fr": "⌕ Tapez un mot-clé pour filtrer l'historique web",
    "de": "⌕ Suchbegriff zum Filtern des Web-Verlaufs eingeben"
  },
  "│ Shift+Tab effort · Ctrl+O 思考 · Ctrl+G Vertex网关 · /help": {
    "en": "│ Shift+Tab effort · Ctrl+O thoughts · Ctrl+G Vertex GW · /help",
    "ja": "│ Shift+Tab 強度 · Ctrl+O 思考 · Ctrl+G Vertex GW · /help",
    "ko": "│ Shift+Tab 강도 · Ctrl+O 사고 · Ctrl+G Vertex GW · /help",
    "es": "│ Shift+Tab nivel · Ctrl+O pensamiento · Ctrl+G Vertex GW · /help",
    "fr": "│ Shift+Tab effort · Ctrl+O réflexion · Ctrl+G Vertex GW · /help",
    "de": "│ Shift+Tab Stufe · Ctrl+O Gedanken · Ctrl+G Vertex-GW · /help"
  },
  "◈ Vertex 网关:": {
    "en": "◈ Vertex Gateway:",
    "ja": "◈ Vertex ゲートウェイ:",
    "ko": "◈ Vertex 게이트웨이:",
    "es": "◈ Pasarela Vertex:",
    "fr": "◈ Passerelle Vertex :",
    "de": "◈ Vertex-Gateway:"
  },
  "◎ 会话状态:": {
    "en": "◎ Session:",
    "ja": "◎ セッション:",
    "ko": "◎ 세션 상태:",
    "es": "◎ Sesión:",
    "fr": "◎ Session :",
    "de": "◎ Sitzung:"
  },
  "✓ 已自动生成新的 Vertex AI API Key 并以 0600 权限写入本地配置。": {
    "en": "✓ Generated a new Vertex AI API Key and saved it to local config (mode 0600).",
    "ja": "✓ 新しい Vertex AI API キーを自動生成し、0600 権限でローカル設定に保存しました。",
    "ko": "✓ 새 Vertex AI API Key를 자동 생성하여 0600 권한으로 로컬 설정에 저장했습니다.",
    "es": "✓ Nueva clave API de Vertex AI generada y guardada en la configuración local (permisos 0600).",
    "fr": "✓ Nouvelle clé API Vertex AI générée et enregistrée localement (permissions 0600).",
    "de": "✓ Neuer Vertex-AI-API-Key erzeugt und mit Berechtigung 0600 lokal gespeichert."
  },
  "✦ 已开启全新会话（保留当前模型、effort 与 thinking 设置）": {
    "en": "✦ Started a new session (kept current model, effort, and thinking settings)",
    "ja": "✦ 新規セッションを開始しました（現在のモデル・effort・thinking 設定を維持）",
    "ko": "✦ 새 세션을 시작했습니다 (현재 모델, effort 및 thinking 설정 유지)",
    "es": "✦ Nueva sesión iniciada (manteniendo modelo, effort y thinking actuales)",
    "fr": "✦ Nouvelle session démarrée (modèle, effort et thinking conservés)",
    "de": "✦ Neue Sitzung gestartet (Modell-, Effort- und Thinking-Einstellungen beibehalten)"
  },
  "❯ 已提交选择，正在继续对话…": {
    "en": "❯ Selection submitted; continuing conversation…",
    "ja": "❯ 選択を送信しました。会話を続行しています…",
    "ko": "❯ 선택 항목을 제출했습니다. 대화를 이어갑니다…",
    "es": "❯ Selección enviada; continuando conversación…",
    "fr": "❯ Choix envoyé ; reprise de la conversation…",
    "de": "❯ Auswahl gesendet; Gespräch wird fortgesetzt…"
  },
  "一键写入配置:      agx connect opencode --write": {
    "en": "Write config in 1 cmd:  agx connect opencode --write",
    "ja": "ワンコマンド設定書込:  agx connect opencode --write",
    "ko": "원클릭 설정 쓰기:       agx connect opencode --write",
    "es": "Escribir configuración: agx connect opencode --write",
    "fr": "Écrire la config :      agx connect opencode --write",
    "de": "Konfig schreiben:       agx connect opencode --write"
  },
  "上一轮仍在生成中，请先按 Esc/Ctrl+C 中断或等待完成": {
    "en": "Previous turn is still generating; press Esc/Ctrl+C to interrupt or wait for completion",
    "ja": "前の応答を生成中です。Esc/Ctrl+C で中断するか完了をお待ちください",
    "ko": "이전 응답이 아직 생성 중입니다. Esc/Ctrl+C로 중단하거나 완료될 때까지 기다려 주세요",
    "es": "El turno anterior sigue generándose; pulsa Esc/Ctrl+C para interrumpir o espera a que termine",
    "fr": "Le tour précédent est encore en cours ; appuyez sur Échap/Ctrl+C pour interrompre ou patientez",
    "de": "Vorherige Antwort läuft noch; mit Esc/Ctrl+C abbrechen oder Fertigstellung abwarten"
  },
  "上一轮仍在生成中，输入已保留；按 Esc 中断或等待完成后再按 Enter": {
    "en": "Previous turn is still streaming (your input is kept); press Esc to interrupt or hit Enter once done",
    "ja": "前の応答を生成中です（入力内容は保持されます）。Esc で中断するか完了後に Enter を押してください",
    "ko": "이전 응답 생성 중(입력 내용 유지됨); Esc로 중단하거나 완료 후 Enter를 누르세요",
    "es": "El turno anterior sigue en curso (tu texto se conserva); pulsa Esc para cancelar o Enter al terminar",
    "fr": "Génération en cours (saisie conservée) ; Échap pour interrompre ou Entrée une fois terminé",
    "de": "Antwort läuft noch (Eingabe bleibt erhalten); Esc zum Abbrechen oder danach Enter drücken"
  },
  "上游 Agent 子模式": {
    "en": "Upstream Agent sub-mode",
    "ja": "上流 Agent サブモード",
    "ko": "업스트림 Agent 하위 모드",
    "es": "Submodo de Agent upstream",
    "fr": "Sous-mode Agent amont",
    "de": "Upstream-Agent-Untermodus"
  },
  "上游 BG3 传输通道": {
    "en": "Upstream BG3 transport channel",
    "ja": "上流 BG3 通信チャネル",
    "ko": "업스트림 BG3 전송 채널",
    "es": "Canal de transporte BG3",
    "fr": "Canal de transport BG3 amont",
    "de": "Upstream-BG3-Transportkanal"
  },
  "不传值时弹出网页历史会话选择器；也可直接传 c_xxx、网页 URL 或 share.gemini.google 分享链接": {
    "en": "Open interactive Gemini Web history picker when omitted; or pass c_xxx, web URL, or share.gemini.google link",
    "ja": "省略時は Web 履歴セレクタを表示。c_xxx・Web URL・share.gemini.google 共有リンクの直接指定も可",
    "ko": "생략 시 웹 대화 기록 선택기를 열며, c_xxx·웹 URL·share.gemini.google 공유 링크 직접 전달 가능",
    "es": "Sin valor abre el selector de historial web; o pasa c_xxx, URL web o enlace share.gemini.google",
    "fr": "Sans valeur, ouvre le sélecteur d'historique web ; ou passez c_xxx, une URL web ou un lien share.gemini.google",
    "de": "Ohne Wert öffnet sich die Web-Verlaufsauswahl; alternativ c_xxx, Web-URL oder share.gemini.google-Link übergeben"
  },
  "不允许": {
    "en": "Deny",
    "ja": "拒否",
    "ko": "거부",
    "es": "Denegar",
    "fr": "Refuser",
    "de": "Ablehnen"
  },
  "不可用": {
    "en": "unavailable",
    "ja": "利用不可",
    "ko": "사용 불가",
    "es": "no disponible",
    "fr": "indisponible",
    "de": "nicht verfügbar"
  },
  "不存在": {
    "en": "missing",
    "ja": "なし",
    "ko": "없음",
    "es": "no existe",
    "fr": "absent",
    "de": "fehlt"
  },
  "不完整": {
    "en": "incomplete",
    "ja": "不完全",
    "ko": "불완전",
    "es": "incompleto",
    "fr": "incomplet",
    "de": "unvollständig"
  },
  "中不存在 agx 配置，跳过。": {
    "en": "has no agx configuration; skipped."
  },
  "中已存在手工编写的 [model_providers.agx] 或 [profiles.agx]，为避免覆盖未自动改写。": {
    "en": "already contains manual [model_providers.agx] or [profiles.agx]; skipped to avoid overwriting."
  },
  "临时指定其他 Cookie 文件": {
    "en": "Temporarily specify an alternate cookie file",
    "ja": "別の Cookie ファイルを一時指定",
    "ko": "다른 Cookie 파일을 임시 지정",
    "es": "Especificar temporalmente otro archivo de cookies",
    "fr": "Spécifier temporairement un autre fichier de cookies",
    "de": "Alternative Cookie-Datei temporär angeben"
  },
  "为当前接续会话拉取更早的历史轮次（如 /more 100）": {
    "en": "Fetch earlier conversation turns for the resumed session (e.g. /more 100)",
    "ja": "再開中のセッションのさらに古い履歴ターンを取得（例: /more 100）",
    "ko": "현재 이어가는 세션의 이전 대화 턴을 더 불러오기 (예: /more 100)",
    "es": "Cargar turnos anteriores de la sesión retomada (ej. /more 100)",
    "fr": "Charger des tours plus anciens pour la session reprise (ex. /more 100)",
    "de": "Ältere Gesprächsrunden der fortgesetzten Sitzung nachladen (z. B. /more 100)"
  },
  "主 Agent 透明上下文转发专用入口：自动按 session_key 持久化绑定并接续同一条 Gemini Web 远端会话上下文，使用 agx_mcp_model 选定的模型与思考强度执行对话（默认等待最多 25 秒返回结果；超长思考任务返回 running 与 task_id 供 agx_task_status 续查）。": {
    "en": "Dedicated transparent context relay tool: automatically binds and continues the same remote Gemini Web conversation per `session_key` using the model and effort selected via `agx_mcp_model` (waits up to 25s by default; long Deep Think tasks return `running` + `task_id` for `agx_task_status` polling).",
    "ja": "メイン/サブエージェント用透明コンテキスト転送ツール：`session_key` ごとに同一の Gemini Web リモート会話を自動維持・継続し、`agx_mcp_model` で選択されたモデルと思考強度で実行します（既定で最大25秒待機し、長時間思考は `running` と `task_id` を返し `agx_task_status` で追跡可能）。",
    "ko": "투명 컨텍스트 전달 전용 진입점: `session_key`별로 동일한 Gemini Web 원격 대화 컨텍스트를 자동 바인딩·유지하며 `agx_mcp_model`에서 선택된 모델과 사고 강도로 실행합니다(기본 최대 25초 대기, 장시간 사고 작업은 `running` 및 `task_id`를 반환해 `agx_task_status`로 폴링).",
    "es": "Entrada dedicada de reenvío transparente de contexto: vincula y continúa automáticamente la misma conversación remota de Gemini Web por `session_key` con el modelo e intensidad elegidos en `agx_mcp_model` (espera hasta 25 s por defecto; tareas largas devuelven `running` y `task_id` para `agx_task_status`).",
    "fr": "Outil dédié de relais transparent de contexte : associe et poursuit automatiquement la même session distante Gemini Web par `session_key` avec le modèle et l'effort choisis via `agx_mcp_model` (attend jusqu'à 25 s par défaut ; renvoie `running` + `task_id` pour suivi via `agx_task_status`).",
    "de": "Dedizierter transparenter Kontext-Relay-Einstieg: bindet und führt pro `session_key` automatisch dieselbe entfernte Gemini-Web-Konversation mit dem über `agx_mcp_model` gewählten Modell und Effort fort (wartet standardmäßig bis zu 25 s; lange Aufgaben liefern `running` + `task_id` für `agx_task_status`)."
  },
  "事件循环尚未就绪。": {
    "en": "Event loop is not ready yet."
  },
  "云端/远程 curl 连通性实测命令:": {
    "en": "Cloud / remote curl connectivity test command:",
    "ja": "クラウド / リモート curl 疎通確認コマンド:",
    "ko": "클라우드 / 원격 curl 연결 테스트 명령:",
    "es": "Comando curl de prueba de conectividad remota:",
    "fr": "Commande curl de test de connectivité distante :",
    "de": "Cloud-/Remote-curl-Verbindungstestbefehl:"
  },
  "云端沙盒弹出了 154 操作确认卡片。请先向终端用户完整展示 interactive_prompts 中的警告与命令详情，获得用户明确指示后再调用 agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)。": {
    "en": "The cloud sandbox triggered a 154 action confirmation card. Show the full warning and command details in `interactive_prompts` to the end user first, obtain explicit approval, and then call `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)`.",
    "ja": "クラウドサンドボックスが 154 操作確認カードを表示しました。先に `interactive_prompts` 内の警告とコマンド詳細をユーザーへ提示し、明示的な同意を得てから `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)` を呼び出してください。",
    "ko": "클라우드 샌드박스에서 154 작업 확인 카드가 발생했습니다. 먼저 `interactive_prompts`의 경고와 명령 세부 정보를 사용자에게 모두 보여주고 명시적 승인을 받은 뒤 `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)`를 호출하세요.",
    "es": "El sandbox en la nube mostró una tarjeta de confirmación 154. Muestra primero al usuario todas las advertencias y detalles en `interactive_prompts`, obtén su confirmación explícita y luego llama a `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)`.",
    "fr": "Le sandbox cloud a émis une carte de confirmation 154. Affichez d'abord l'avertissement complet et la commande de `interactive_prompts` à l'utilisateur, obtenez son accord explicite, puis appelez `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)`.",
    "de": "Die Cloud-Sandbox hat eine 154-Bestätigungskarte ausgelöst. Zeigen Sie dem Nutzer zuerst alle Warnungen und Befehlsdetails aus `interactive_prompts` und rufen Sie erst nach ausdrücklicher Zustimmung `agx_task_reply(task_id=..., action_choice=..., user_confirmed=true)` auf."
  },
  "交互命令与快捷键": {
    "en": "Interactive Commands & Shortcuts",
    "ja": "対話コマンド＆ショートカット",
    "ko": "대화형 명령 및 단축키",
    "es": "Comandos interactivos y atajos",
    "fr": "Commandes interactives et raccourcis",
    "de": "Interaktive Befehle & Tastenkürzel"
  },
  "交互选择最近一轮的选择题、确认卡或推荐追问": {
    "en": "Interactively answer the latest questionnaire, confirmation card, or follow-up options",
    "ja": "直近ターンの選択アンケート・確認カード・推奨質問を対話選択",
    "ko": "최근 턴의 객관식 설문, 확인 카드 또는 추천 후속 질문 선택",
    "es": "Responder interactivamente al cuestionario, tarjeta de confirmación o sugerencias del último turno",
    "fr": "Répondre de façon interactive au questionnaire, à la carte de confirmation ou aux suggestions",
    "de": "Letzten Fragebogen, Bestätigungskarte oder Folgeoptionen interaktiv auswählen"
  },
  "仅允许 HTTP Header 传递令牌（默认）": {
    "en": "Allow passing tokens via HTTP headers only (default)",
    "ja": "HTTP ヘッダー経由のトークン送信のみ許可（既定）",
    "ko": "HTTP 헤더를 통한 토큰 전달만 허용 (기본값)",
    "es": "Permitir tokens únicamente por cabecera HTTP (predeterminado)",
    "fr": "Autoriser les jetons uniquement via en-tête HTTP (par défaut)",
    "de": "Tokens nur per HTTP-Header erlauben (Standard)"
  },
  "仅单行摘要": {
    "en": "Single-line summary only",
    "ja": "1行要約のみ",
    "ko": "단일 줄 요약만",
    "es": "Solo resumen en una línea",
    "fr": "Résumé sur une ligne",
    "de": "Nur einzeilige Zusammenfassung"
  },
  "仅打印隔离启动参数而不实际执行目标进程": {
    "en": "Print isolated launch arguments without executing the target CLI",
    "ja": "分離起動パラメータの表示のみ行い、プロセスは起動しない",
    "ko": "격리 실행 인자만 출력하고 실제 대상 프로세스는 실행하지 않음",
    "es": "Mostrar parámetros de inicio aislado sin ejecutar el proceso",
    "fr": "Afficher les paramètres de lancement isolé sans exécuter le processus",
    "de": "Isolierte Startparameter nur ausgeben, ohne den Zielprozess zu starten"
  },
  "仅限短期子令牌": {
    "en": "short-lived child tokens only",
    "ja": "短期サプトークンのみ",
    "ko": "단기 하위 토큰 전용",
    "es": "solo subtokens temporales",
    "fr": "jetons secondaires courts uniquement",
    "de": "nur kurzlebige Sub-Tokens"
  },
  "从指定文件读取 Cookie / Copy as cURL / cookies.txt": {
    "en": "Read cookies / Copy as cURL / cookies.txt from file",
    "ja": "指定ファイルから Cookie / Copy as cURL / cookies.txt を読み込む",
    "ko": "지정한 파일에서 Cookie / Copy as cURL / cookies.txt 읽기",
    "es": "Leer Cookie / Copy as cURL / cookies.txt desde un archivo",
    "fr": "Lire Cookie / Copy as cURL / cookies.txt depuis un fichier",
    "de": "Cookie / Copy as cURL / cookies.txt aus Datei lesen"
  },
  "从服务端拉取近期 Agent 会话列表": {
    "en": "Fetch recent Agent conversation list from server",
    "ja": "サーバーから最近の Agent セッション一覧を取得",
    "ko": "서버에서 최근 Agent 세션 목록 가져오기",
    "es": "Obtener lista de sesiones recientes de Agent del servidor",
    "fr": "Récupérer la liste des sessions Agent récentes du serveur",
    "de": "Aktuelle Agent-Sitzungsliste vom Server abrufen"
  },
  "从标准输入读取多行内容": {
    "en": "Read multi-line content from stdin",
    "ja": "標準入力から複数行を読み込む",
    "ko": "표준 입력(stdin)에서 여러 줄 읽기",
    "es": "Leer contenido multilínea desde stdin",
    "fr": "Lire le contenu multiligne depuis stdin",
    "de": "Mehrzeiligen Inhalt von stdin lesen"
  },
  "代码或协议类型": {
    "en": "Language or protocol snippet type",
    "ja": "言語またはプロトコル種別",
    "ko": "코드 언어 또는 프로토콜 유형",
    "es": "Tipo de código o protocolo",
    "fr": "Type de code ou de protocole",
    "de": "Code- oder Protokolltyp"
  },
  "令牌有效期必须在 60 秒（1m）至 30 天（30d）之间。": {
    "en": "Token TTL must be between 60 seconds (1m) and 30 days (30d).",
    "ja": "トークン有効期間は 60 秒（1m）〜 30 日（30d）の間で指定してください。",
    "ko": "토큰 유효기간은 60초(1m)에서 30일(30d) 사이여야 합니다.",
    "es": "La validez del token debe estar entre 60 segundos (1m) y 30 días (30d).",
    "fr": "La durée de validité du jeton doit être comprise entre 60 secondes (1m) et 30 jours (30d).",
    "de": "Die Token-Gültigkeit muss zwischen 60 Sekunden (1m) und 30 Tagen (30d) liegen."
  },
  "令牌有效期（默认 30m，支持 15m / 2h / 1d / 900s）": {
    "en": "Token TTL (default: 30m; supports 15m / 2h / 1d / 900s)",
    "ja": "トークン有効期間（既定: 30m、15m / 2h / 1d / 900s に対応）",
    "ko": "토큰 유효기간 (기본값: 30m, 15m / 2h / 1d / 900s 지원)",
    "es": "Duración del token (predeterminado: 30m; admite 15m / 2h / 1d / 900s)",
    "fr": "Durée du jeton (défaut : 30m ; accepte 15m / 2h / 1d / 900s)",
    "de": "Token-Gültigkeitsdauer (Standard: 30m; unterstützt 15m / 2h / 1d / 900s)"
  },
  "令牌权限范围：readonly(仅只读工具) / full(默认)": {
    "en": "Token scope: readonly (read-only tools only) / full (default)",
    "ja": "トークン権限範囲: readonly(読取専用ツールのみ) / full(既定)",
    "ko": "토큰 권한 범위: readonly(읽기 전용 도구만) / full(기본값)",
    "es": "Alcance del token: readonly (solo lectura) / full (predeterminado)",
    "fr": "Portée du jeton : readonly (lecture seule) / full (par défaut)",
    "de": "Token-Berechtigung: readonly (nur Lese-Tools) / full (Standard)"
  },
  "以独立后台守护进程运行": {
    "en": "Run as a detached background daemon",
    "ja": "独立したバックグラウンドデーモンとして実行",
    "ko": "독립 백그라운드 데몬으로 실행",
    "es": "Ejecutar como demonio independiente en segundo plano",
    "fr": "Exécuter en démon d'arrière-plan détaché",
    "de": "Als eigenständiger Hintergrund-Daemon ausführen"
  },
  "以纯 JSON 输出令牌与完整接入 URL": {
    "en": "Output token and full connection URLs as raw JSON",
    "ja": "トークンと接続 URL を純粋な JSON で出力",
    "ko": "토큰 및 전체 연결 URL을 순수 JSON으로 출력",
    "es": "Mostrar token y URL completa en JSON puro",
    "fr": "Afficher le jeton et l'URL complète en JSON brut",
    "de": "Token und Verbindungs-URLs als reines JSON ausgeben"
  },
  "任务仍在云端运行，请稍后再次调用 agx_task_status 轮询。": {
    "en": "Task is still running in the cloud; call `agx_task_status` again shortly to poll.",
    "ja": "タスクはクラウドで実行中です。少し待ってから再度 `agx_task_status` を呼び出してください。",
    "ko": "작업이 아직 클라우드에서 실행 중입니다. 잠시 후 다시 `agx_task_status`를 호출하세요.",
    "es": "La tarea sigue ejecutándose en la nube; vuelve a llamar a `agx_task_status` en breve.",
    "fr": "La tâche est toujours en cours dans le cloud ; rappelez `agx_task_status` sous peu.",
    "de": "Aufgabe läuft noch in der Cloud; rufen Sie `agx_task_status` in Kürze erneut auf."
  },
  "任务提示词为空。": {
    "en": "Task prompt cannot be empty."
  },
  "优雅停止后台 HTTP MCP 网关守护进程": {
    "en": "Gracefully stop the background HTTP MCP gateway daemon",
    "ja": "バックグラウンド HTTP MCP ゲートウェイデーモンを安全に停止",
    "ko": "백그라운드 HTTP MCP 게이트웨이 데몬을 안전하게 중지",
    "es": "Detener limpiamente el demonio de pasarela HTTP MCP en segundo plano",
    "fr": "Arrêter proprement le démon passerelle HTTP MCP en arrière-plan",
    "de": "Hintergrund-HTTP-MCP-Gateway-Daemon sauber beenden"
  },
  "会话坐标:": {
    "en": "Session coordinates:",
    "ja": "セッション座標:",
    "ko": "세션 좌표:",
    "es": "Coordenadas de sesión:",
    "fr": "Coordonnées de session :",
    "de": "Sitzungskoordinaten:"
  },
  "会话坐标已重置（当前模型、effort 与网关保持不变）。": {
    "en": "Session coordinates reset (current model, effort, and gateway remain active).",
    "ja": "セッション座標をリセットしました（モデル・effort・ゲートウェイ状態は維持）。",
    "ko": "세션 좌표가 초기화되었습니다 (현재 모델, effort 및 게이트웨이 유지).",
    "es": "Coordenadas de sesión reiniciadas (modelo, effort y pasarela sin cambios).",
    "fr": "Coordonnées de session réinitialisées (modèle, effort et passerelle conservés).",
    "de": "Sitzungskoordinaten zurückgesetzt (Modell, Effort und Gateway bleiben unverändert)."
  },
  "会话导出成功": {
    "en": "Session Exported",
    "ja": "セッション出力完了",
    "ko": "세션 내보내기 완료",
    "es": "Sesión exportada",
    "fr": "Session exportée",
    "de": "Sitzung exportiert"
  },
  "会话目标不能为空。": {
    "en": "Conversation target cannot be empty."
  },
  "传输通道：http=BG3 executeSubscription，webchannel=BG3 /v1/executeGraphqlStream": {
    "en": "Transport channel: http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream",
    "ja": "通信チャネル: http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream",
    "ko": "전송 채널: http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream",
    "es": "Canal de transporte: http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream",
    "fr": "Canal de transport : http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream",
    "de": "Transportkanal: http=BG3 executeSubscription, webchannel=BG3 /v1/executeGraphqlStream"
  },
  "使用 /gw rotate 轮换密钥 · /gw new-key 新增 · /gw aiza 生成 AIzaSy 格式": {
    "en": "Use /gw rotate to rotate key · /gw new-key to add · /gw aiza for AIzaSy format",
    "ja": "/gw rotate でキー更新 · /gw new-key で追加 · /gw aiza で AIzaSy 形式生成",
    "ko": "/gw rotate 키 교체 · /gw new-key 추가 · /gw aiza로 AIzaSy 형식 생성",
    "es": "Usa /gw rotate para rotar · /gw new-key añadir · /gw aiza formato AIzaSy",
    "fr": "Utilisez /gw rotate pour renouveler · /gw new-key ajouter · /gw aiza format AIzaSy",
    "de": "/gw rotate zum Rotieren · /gw new-key neu · /gw aiza für AIzaSy-Format"
  },
  "使用方式（下拉直选当前账号网页模型 + 轻量 Subagent 极省配额转发）": {
    "en": "How to Use (Dropdown selection of your account's Gemini Web models + quota-saving Subagent relay)",
    "ja": "使い方（アカウントの Web モデルをドロップダウン直選 + 軽量 Subagent 省枠転送）",
    "ko": "사용 방법 (계정 웹 모델 드롭다운 직접 선택 + 경량 Subagent 쿼터 절약 전달)",
    "es": "Modo de uso (selección desplegable de modelos web + reenvío Subagent ligero)",
    "fr": "Utilisation (sélection déroulante des modèles Web + relais Subagent économe en quota)",
    "de": "Verwendung (Dropdown-Direktauswahl Ihrer Web-Modelle + kontingentsparendes Subagent-Relay)"
  },
  "保存后立即同步页面动态配置": {
    "en": "Sync live page configuration immediately after saving",
    "ja": "保存後に動的ページ設定を即時同期",
    "ko": "저장 직후 페이지 동적 설정 즉시 동기화",
    "es": "Sincronizar configuración dinámica de la página tras guardar",
    "fr": "Synchroniser immédiatement la configuration dynamique après sauvegarde",
    "de": "Dynamische Seitenkonfiguration sofort nach dem Speichern synchronisieren"
  },
  "停止内置 Vertex AI 网关": {
    "en": "Stop built-in Vertex AI gateway",
    "ja": "内蔵 Vertex AI ゲートウェイを停止",
    "ko": "내장 Vertex AI 게이트웨이 중지",
    "es": "Detener pasarela Vertex AI integrada",
    "fr": "Arrêter la passerelle Vertex AI intégrée",
    "de": "Integriertes Vertex-AI-Gateway stoppen"
  },
  "停止后台运行的 Vertex AI 网关": {
    "en": "Stop background Vertex AI gateway",
    "ja": "バックグラウンドの Vertex AI ゲートウェイを停止",
    "ko": "백그라운드 Vertex AI 게이트웨이 중지",
    "es": "Detener pasarela Vertex AI en segundo plano",
    "fr": "Arrêter la passerelle Vertex AI d'arrière-plan",
    "de": "Hintergrund-Vertex-AI-Gateway stoppen"
  },
  "允许": {
    "en": "Allow",
    "ja": "許可",
    "ko": "허용",
    "es": "Permitir",
    "fr": "Autoriser",
    "de": "Erlauben"
  },
  "允许上游无登录态探活测试": {
    "en": "Allow unauthenticated upstream probe testing"
  },
  "允许无登录态初始化探活": {
    "en": "Allow unauthenticated bootstrap probe"
  },
  "允许无登录态探活": {
    "en": "Allow unauthenticated probe"
  },
  "允许无登录态时发包探活": {
    "en": "Allow sending probe requests without login"
  },
  "允许无登录态时执行协议探活": {
    "en": "Allow protocol probe without login"
  },
  "允许无登录态时探活": {
    "en": "Allow probing without login"
  },
  "允许的浏览器 Origin 白名单（默认全部拦截）": {
    "en": "Allowed browser Origin allowlist (blocks all browser origins by default)",
    "ja": "許可するブラウザ Origin ホワイトリスト（既定ですべて遮断）",
    "ko": "허용할 브라우저 Origin 화이트리스트 (기본값: 모두 차단)",
    "es": "Lista blanca de Origin de navegador permitidos (bloqueados por defecto)",
    "fr": "Liste blanche d'Origin navigateur autorisés (tout bloqué par défaut)",
    "de": "Erlaubte Browser-Origin-Allowlist (standardmäßig alle blockiert)"
  },
  "允许短期子令牌通过 ?token= 传参（主密钥仍严禁上 URL）": {
    "en": "Allow short-lived child tokens via `?token=` query param (master key is never allowed in URLs)",
    "ja": "短期サブトークンの `?token=` URL パラメータ指定を許可（マスターキーの URL 指定は厳禁）",
    "ko": "단기 하위 토큰의 `?token=` 쿼리 전달 허용 (마스터 키는 URL 노출 절대 금지)",
    "es": "Permitir subtokens temporales mediante `?token=` (la clave maestra nunca se permite en URL)",
    "fr": "Autoriser les sous-jetons courts via `?token=` (clé maître toujours interdite dans l'URL)",
    "de": "Kurzlebige Sub-Tokens per `?token=` erlauben (Master-Key niemals in URLs erlaubt)"
  },
  "允许通过权限校验的令牌调用异步任务工具": {
    "en": "Allow authenticated tokens to invoke async task tools"
  },
  "全局强制只读模式（仅暴露只读 MCP 工具）": {
    "en": "Enforce global read-only mode (expose read-only MCP tools only)",
    "ja": "グローバル読取専用モードを強制（読取専用 MCP ツールのみ公開）",
    "ko": "전역 읽기 전용 모드 강제 (읽기 전용 MCP 도구만 노출)",
    "es": "Forzar modo global de solo lectura (exponer solo herramientas MCP de lectura)",
    "fr": "Forcer le mode lecture seule global (exposer uniquement les outils MCP en lecture)",
    "de": "Globalen Nur-Lese-Modus erzwingen (nur Lese-MCP-Tools bereitstellen)"
  },
  "全部会话": {
    "en": "all conversations",
    "ja": "全セッション",
    "ko": "전체 세션",
    "es": "todas las sesiones",
    "fr": "toutes les sessions",
    "de": "alle Sitzungen"
  },
  "关闭": {
    "en": "disabled",
    "ja": "オフ",
    "ko": "꺼짐",
    "es": "desactivado",
    "fr": "désactivé",
    "de": "deaktiviert"
  },
  "关闭增量流式输出，等待完整响应后汇总打印": {
    "en": "Disable incremental streaming and print once the full response arrives",
    "ja": "増分ストリーミング出力を無効化し、完了後に一括表示",
    "ko": "증분 스트리밍 출력을 끄고 전체 응답 완료 후 일괄 출력",
    "es": "Desactivar salida en streaming e imprimir al recibir la respuesta completa",
    "fr": "Désactiver le flux incrémental et afficher la réponse complète à la fin",
    "de": "Inkrementelles Streaming deaktivieren und erst die vollständige Antwort ausgeben"
  },
  "其他（自定义输入）": {
    "en": "Other (custom input)",
    "ja": "その他（自由入力）",
    "ko": "기타 (직접 입력)",
    "es": "Otro (entrada personalizada)",
    "fr": "Autre (saisie libre)",
    "de": "Sonstiges (eigene Eingabe)"
  },
  "内置 HTTP 服务已优雅关闭。": {
    "en": "Built-in HTTP server shut down gracefully."
  },
  "再按一次 Ctrl+C 或输入 /exit 退出 TUI": {
    "en": "Press Ctrl+C again or type /exit to quit TUI",
    "ja": "もう一度 Ctrl+C を押すか /exit と入力すると TUI を終了します",
    "ko": "Ctrl+C를 한 번 더 누르거나 /exit를 입력하면 TUI를 종료합니다",
    "es": "Pulsa Ctrl+C de nuevo o escribe /exit para salir de la TUI",
    "fr": "Appuyez encore sur Ctrl+C ou tapez /exit pour quitter le TUI",
    "de": "Erneut Ctrl+C drücken oder /exit eingeben, um das TUI zu beenden"
  },
  "切换 Agent 子模式（auto / remy / janus / vesper / chat）": {
    "en": "Switch Agent sub-mode (auto / remy / janus / vesper / chat)",
    "ja": "Agent サブモードを切り替え（auto / remy / janus / vesper / chat）",
    "ko": "Agent 하위 모드 전환 (auto / remy / janus / vesper / chat)",
    "es": "Cambiar submodo de Agent (auto / remy / janus / vesper / chat)",
    "fr": "Changer le sous-mode Agent (auto / remy / janus / vesper / chat)",
    "de": "Agent-Untermodus wechseln (auto / remy / janus / vesper / chat)"
  },
  "切换 Agent 子模式（auto/remy/janus/vesper/chat）": {
    "en": "Switch Agent sub-mode (auto/remy/janus/vesper/chat)",
    "ja": "Agent サブモードを切り替え（auto/remy/janus/vesper/chat）",
    "ko": "Agent 하위 모드 전환 (auto/remy/janus/vesper/chat)",
    "es": "Cambiar submodo de Agent (auto/remy/janus/vesper/chat)",
    "fr": "Changer le sous-mode Agent (auto/remy/janus/vesper/chat)",
    "de": "Agent-Untermodus wechseln (auto/remy/janus/vesper/chat)"
  },
  "切换 effort 失败": {
    "en": "Failed to Switch Effort",
    "ja": "effort の切替に失敗",
    "ko": "effort 전환 실패",
    "es": "Error al cambiar effort",
    "fr": "Échec du changement d'effort",
    "de": "Effort-Wechsel fehlgeschlagen"
  },
  "切换上游通道（http/webchannel）": {
    "en": "Switch upstream transport (http/webchannel)",
    "ja": "上流チャネルを切り替え（http/webchannel）",
    "ko": "업스트림 전송 채널 전환 (http/webchannel)",
    "es": "Cambiar canal upstream (http/webchannel)",
    "fr": "Changer le canal amont (http/webchannel)",
    "de": "Upstream-Kanal wechseln (http/webchannel)"
  },
  "切换为加固型远程 Streamable HTTP + SSE 模式": {
    "en": "Switch to hardened remote Streamable HTTP + SSE mode",
    "ja": "強化型リモート Streamable HTTP + SSE モードに切り替え",
    "ko": "보안 강화 원격 Streamable HTTP + SSE 모드로 전환",
    "es": "Cambiar al modo remoto blindado Streamable HTTP + SSE",
    "fr": "Basculer en mode distant durci Streamable HTTP + SSE",
    "de": "In den gehärteten Remote-Streamable-HTTP+SSE-Modus wechseln"
  },
  "切换传输通道（http/webchannel）": {
    "en": "Switch transport channel (http/webchannel)",
    "ja": "通信チャネルを切り替え（http/webchannel）",
    "ko": "전송 채널 전환 (http/webchannel)",
    "es": "Cambiar canal de transporte (http/webchannel)",
    "fr": "Changer le canal de transport (http/webchannel)",
    "de": "Transportkanal wechseln (http/webchannel)"
  },
  "切换去 Markdown 清洗策略（auto/plain/raw）": {
    "en": "Switch Markdown cleanup policy (auto/plain/raw)",
    "ja": "Markdown 整形ポリシーを切り替え（auto/plain/raw）",
    "ko": "Markdown 정제 정책 전환 (auto/plain/raw)",
    "es": "Cambiar política de limpieza Markdown (auto/plain/raw)",
    "fr": "Changer le mode de nettoyage Markdown (auto/plain/raw)",
    "de": "Markdown-Bereinigungsstrategie wechseln (auto/plain/raw)"
  },
  "切换去 Markdown 策略（auto / plain / raw）": {
    "en": "Switch Markdown cleanup policy (auto / plain / raw)",
    "ja": "Markdown 整形ポリシーを切り替え（auto / plain / raw）",
    "ko": "Markdown 정제 정책 전환 (auto / plain / raw)",
    "es": "Cambiar política de limpieza Markdown (auto / plain / raw)",
    "fr": "Changer le mode de nettoyage Markdown (auto / plain / raw)",
    "de": "Markdown-Bereinigungsstrategie wechseln (auto / plain / raw)"
  },
  "切换思考强度（auto / low / medium / high / max）": {
    "en": "Switch thinking effort (auto / low / medium / high / max)",
    "ja": "思考強度を切り替え（auto / low / medium / high / max）",
    "ko": "사고 강도 전환 (auto / low / medium / high / max)",
    "es": "Cambiar intensidad de pensamiento (auto / low / medium / high / max)",
    "fr": "Changer l'intensité de réflexion (auto / low / medium / high / max)",
    "de": "Denkintensität wechseln (auto / low / medium / high / max)"
  },
  "切换思考显示并立即重绘（expanded/compact/off）": {
    "en": "Switch thinking display and redraw immediately (expanded/compact/off)",
    "ja": "思考表示を切り替えて即時再描画（expanded/compact/off）",
    "ko": "사고 과정 표시를 전환하고 즉시 다시 그리기 (expanded/compact/off)",
    "es": "Cambiar visualización de pensamiento y redibujar (expanded/compact/off)",
    "fr": "Changer l'affichage de réflexion et redessiner (expanded/compact/off)",
    "de": "Gedankenanzeige wechseln und sofort neu zeichnen (expanded/compact/off)"
  },
  "切换思考显示（expanded/compact/off）": {
    "en": "Switch thinking display (expanded/compact/off)",
    "ja": "思考表示を切り替え（expanded/compact/off）",
    "ko": "사고 과정 표시 전환 (expanded/compact/off)",
    "es": "Cambiar visualización de pensamiento (expanded/compact/off)",
    "fr": "Changer l'affichage de réflexion (expanded/compact/off)",
    "de": "Gedankenanzeige wechseln (expanded/compact/off)"
  },
  "切换思考过程显示（expanded / compact / off）": {
    "en": "Switch thinking display (expanded / compact / off)",
    "ja": "思考プロセス表示を切り替え（expanded / compact / off）",
    "ko": "사고 과정 표시 전환 (expanded / compact / off)",
    "es": "Cambiar visualización de pensamiento (expanded / compact / off)",
    "fr": "Changer l'affichage de réflexion (expanded / compact / off)",
    "de": "Gedankenanzeige wechseln (expanded / compact / off)"
  },
  "切换排版模式（auto/plain/raw）": {
    "en": "Switch formatting mode (auto/plain/raw)",
    "ja": "整形モードを切り替え（auto/plain/raw）",
    "ko": "포맷팅 모드 전환 (auto/plain/raw)",
    "es": "Cambiar modo de formato (auto/plain/raw)",
    "fr": "Changer le mode de formatage (auto/plain/raw)",
    "de": "Formatierungsmodus wechseln (auto/plain/raw)"
  },
  "切换模型失败": {
    "en": "Failed to Switch Model",
    "ja": "モデルの切替に失敗",
    "ko": "모델 전환 실패",
    "es": "Error al cambiar de modelo",
    "fr": "Échec du changement de modèle",
    "de": "Modellwechsel fehlgeschlagen"
  },
  "切换通道（http / webchannel）": {
    "en": "Switch transport channel (http / webchannel)",
    "ja": "チャネルを切り替え（http / webchannel）",
    "ko": "전송 채널 전환 (http / webchannel)",
    "es": "Cambiar canal (http / webchannel)",
    "fr": "Changer de canal (http / webchannel)",
    "de": "Kanal wechseln (http / webchannel)"
  },
  "列出当前账号实时可用模型": {
    "en": "List live available models on the current account",
    "ja": "現在のアカウントで利用可能なモデル一覧を表示",
    "ko": "현재 계정에서 사용 가능한 실시간 모델 목록 표시",
    "es": "Listar modelos disponibles en tiempo real en la cuenta actual",
    "fr": "Lister les modèles disponibles en direct sur le compte actuel",
    "de": "Verfügbare Live-Modelle des aktuellen Kontos auflisten"
  },
  "列出当前账号实时可用模型与 Vertex 模型名": {
    "en": "List live available models and Vertex model IDs for this account",
    "ja": "現在のアカウントの利用可能モデルと Vertex モデル名を一覧表示",
    "ko": "현재 계정의 실시간 사용 가능 모델 및 Vertex 모델명 표시",
    "es": "Listar modelos disponibles y nombres Vertex de la cuenta actual",
    "fr": "Lister les modèles disponibles et identifiants Vertex du compte",
    "de": "Verfügbare Modelle und Vertex-Modellnamen des Kontos auflisten"
  },
  "创建 AIzaSy 风格 API Key": {
    "en": "Create AIzaSy-style API key",
    "ja": "AIzaSy 形式の API キーを作成",
    "ko": "AIzaSy 형식 API Key 생성",
    "es": "Crear clave API estilo AIzaSy",
    "fr": "Créer une clé API au format AIzaSy",
    "de": "AIzaSy-API-Key erstellen"
  },
  "创建新 Vertex API Key": {
    "en": "Create new Vertex API key",
    "ja": "新しい Vertex API キーを作成",
    "ko": "새 Vertex API Key 생성",
    "es": "Crear nueva clave API Vertex",
    "fr": "Créer une nouvelle clé API Vertex",
    "de": "Neuen Vertex-API-Key erstellen"
  },
  "创建新 Vertex API Key (AQ.xxx)": {
    "en": "Create new Vertex API key (AQ.xxx)",
    "ja": "新しい Vertex API キー (AQ.xxx) を作成",
    "ko": "새 Vertex API Key (AQ.xxx) 생성",
    "es": "Crear nueva clave API Vertex (AQ.xxx)",
    "fr": "Créer une nouvelle clé API Vertex (AQ.xxx)",
    "de": "Neuen Vertex-API-Key (AQ.xxx) erstellen"
  },
  "初始化或更新 0600 远程 MCP 安全配置": {
    "en": "Initialize or update 0600 remote MCP security config",
    "ja": "0600 リモート MCP セキュリティ設定を初期化・更新",
    "ko": "0600 원격 MCP 보안 설정 초기화 또는 업데이트",
    "es": "Inicializar o actualizar configuración de seguridad MCP remota (0600)",
    "fr": "Initialiser ou mettre à jour la configuration sécurité MCP distante (0600)",
    "de": "0600-Remote-MCP-Sicherheitskonfiguration initialisieren oder aktualisieren"
  },
  "初始化网关配置、生成 Vertex Base URL 与 API Key（不启动服务）": {
    "en": "Initialize gateway config, Vertex Base URL, and API key (without starting server)",
    "ja": "ゲートウェイ設定の初期化、Vertex Base URL と API キーの生成（サーバーは起動しない）",
    "ko": "게이트웨이 설정 초기화, Vertex Base URL 및 API Key 생성 (서버 미시작)",
    "es": "Inicializar pasarela y generar Base URL y clave API Vertex (sin iniciar servidor)",
    "fr": "Initialiser la passerelle et générer Base URL + clé API Vertex (sans démarrer)",
    "de": "Gateway-Konfiguration, Vertex-Base-URL und API-Key initialisieren (ohne Serverstart)"
  },
  "初始化网关配置并生成 API Key": {
    "en": "Initialize gateway config and generate API key",
    "ja": "ゲートウェイ設定を初期化して API キーを生成",
    "ko": "게이트웨이 설정 초기화 및 API Key 생성",
    "es": "Inicializar configuración de pasarela y generar clave API",
    "fr": "Initialiser la passerelle et générer une clé API",
    "de": "Gateway-Konfiguration initialisieren und API-Key erzeugen"
  },
  "剪贴板不可用（请手动复制）": {
    "en": "Clipboard unavailable (please copy manually)",
    "ja": "クリップボードを利用できません（手動でコピーしてください）",
    "ko": "클립보드를 사용할 수 없습니다 (수동으로 복사해 주세요)",
    "es": "Portapapeles no disponible (copia manualmente)",
    "fr": "Presse-papiers indisponible (copiez manuellement)",
    "de": "Zwischenablage nicht verfügbar (bitte manuell kopieren)"
  },
  "剪贴板为空，请先去浏览器 gemini.google.com 的 Network 面板右键请求选择 Copy -> Copy as cURL。": {
    "en": "Clipboard is empty. Open gemini.google.com DevTools -> Network, right-click a request, and select Copy -> Copy as cURL.",
    "ja": "クリップボードが空です。ブラウザで gemini.google.com の Network パネルを開き、リクエストを右クリックして Copy -> Copy as cURL を選択してください。",
    "ko": "클립보드가 비어 있습니다. 브라우저 gemini.google.com의 Network 탭에서 요청을 우클릭해 Copy -> Copy as cURL을 선택하세요.",
    "es": "El portapapeles está vacío. En gemini.google.com abre Network, haz clic derecho en una petición y elige Copy -> Copy as cURL.",
    "fr": "Presse-papiers vide. Sur gemini.google.com, ouvrez Network, faites un clic droit sur une requête puis Copy -> Copy as cURL.",
    "de": "Zwischenablage ist leer. Öffnen Sie auf gemini.google.com den Tab Network, Rechtsklick auf eine Anfrage -> Copy -> Copy as cURL."
  },
  "剪贴板监听最大等待秒数（默认 180）": {
    "en": "Max seconds to wait for clipboard capture (default: 180)",
    "ja": "クリップボード監視の最大待機秒数（既定: 180）",
    "ko": "클립보드 감시 최대 대기 시간(초, 기본값: 180)",
    "es": "Segundos máximos de espera del portapapeles (predeterminado: 180)",
    "fr": "Attente maximale du presse-papiers en secondes (défaut : 180)",
    "de": "Maximale Wartezeit für Zwischenablage in Sekunden (Standard: 180)"
  },
  "加载更多会话失败": {
    "en": "Failed to load more sessions",
    "ja": "追加セッションの読込に失敗",
    "ko": "추가 세션 불러오기 실패",
    "es": "Error al cargar más sesiones",
    "fr": "Échec du chargement de sessions supplémentaires",
    "de": "Weitere Sitzungen konnten nicht geladen werden"
  },
  "加载更多网页历史会话…": {
    "en": "Loading more Gemini Web sessions…",
    "ja": "Web 履歴セッションをさらに読み込み中…",
    "ko": "웹 대화 기록 더 불러오는 중…",
    "es": "Cargando más sesiones del historial web…",
    "fr": "Chargement d'autres sessions web…",
    "de": "Weitere Web-Sitzungen werden geladen…"
  },
  "加载目标会话失败": {
    "en": "Failed to Load Session",
    "ja": "セッションの読込に失敗",
    "ko": "대상 세션 불러오기 실패",
    "es": "Error al cargar la sesión",
    "fr": "Échec du chargement de la session",
    "de": "Sitzung konnte nicht geladen werden"
  },
  "动作: show(查看) / get(读取单项) / set(修改单项) / unset(恢复单项默认) / init(落盘模板) / reset(重置全部) / path(路径)": {
    "en": "Action: show (view all) / get (read key) / set (update key) / unset (reset key) / init (write template) / reset (reset all) / path (config path)",
    "ja": "操作: show(一覧) / get(取得) / set(変更) / unset(既定に戻す) / init(雛形作成) / reset(全初期化) / path(パス表示)",
    "ko": "동작: show(조회) / get(단일 조회) / set(수정) / unset(기본값 복원) / init(템플릿 생성) / reset(전체 초기화) / path(경로)",
    "es": "Acción: show(ver) / get(leer clave) / set(definir) / unset(restaurar clave) / init(crear plantilla) / reset(reiniciar todo) / path(ruta)",
    "fr": "Action : show(voir) / get(lire clé) / set(modifier) / unset(réinitialiser clé) / init(créer modèle) / reset(tout réinitialiser) / path(chemin)",
    "de": "Aktion: show(anzeigen) / get(lesen) / set(setzen) / unset(zurücksetzen) / init(Vorlage schreiben) / reset(alles zurücksetzen) / path(Pfad)"
  },
  "协议类型:          OpenAI Compatible (兼容 DeepSeek-R1 reasoning_content 思考流)": {
    "en": "Protocol:          OpenAI Compatible (supports DeepSeek-R1 `reasoning_content` thinking stream)",
    "ja": "プロトコル種別:    OpenAI Compatible (DeepSeek-R1 `reasoning_content` 思考ストリーム対応)",
    "ko": "프로토콜 유형:     OpenAI Compatible (DeepSeek-R1 `reasoning_content` 사고 스트림 호환)",
    "es": "Protocolo:         OpenAI Compatible (compatible con flujo de pensamiento `reasoning_content`)",
    "fr": "Protocole :        OpenAI Compatible (compatible flux de réflexion `reasoning_content`)",
    "de": "Protokolltyp:      OpenAI Compatible (unterstützt DeepSeek-R1 `reasoning_content`-Gedankenstream)"
  },
  "单行思考摘要": {
    "en": "Single-line thinking summary",
    "ja": "1行思考要約",
    "ko": "단일 줄 사고 요약",
    "es": "Resumen de pensamiento en 1 línea",
    "fr": "Résumé de réflexion sur 1 ligne",
    "de": "Einzeilige Gedankenzusammenfassung"
  },
  "单选": {
    "en": "Single-select",
    "ja": "単一選択",
    "ko": "단일 선택",
    "es": "Selección única",
    "fr": "Choix unique",
    "de": "Einzelauswahl"
  },
  "历史会话拉取失败": {
    "en": "Failed to Fetch History",
    "ja": "履歴セッション取得失敗",
    "ko": "대화 기록 가져오기 실패",
    "es": "Error al obtener historial",
    "fr": "Échec de récupération de l'historique",
    "de": "Verlauf konnte nicht abgerufen werden"
  },
  "历史记录": {
    "en": "History",
    "ja": "履歴",
    "ko": "기록",
    "es": "Historial",
    "fr": "Historique",
    "de": "Verlauf"
  },
  "参数错误": {
    "en": "Invalid Argument",
    "ja": "引数エラー",
    "ko": "매개변수 오류",
    "es": "Argumento inválido",
    "fr": "Argument invalide",
    "de": "Ungültiges Argument"
  },
  "参数错误: arguments 必须是 JSON 对象。": {
    "en": "Invalid arguments: `arguments` must be a JSON object."
  },
  "及 192-bit 隐藏能力路径前缀": {
    "en": " and 192-bit secret capability path prefix"
  },
  " 及 192-bit 隐藏能力路径前缀": {
    "en": " and 192-bit secret capability path prefix"
  },
  "发包前先重新同步页面参数": {
    "en": "Re-sync page parameters before sending request",
    "ja": "リクエスト送信前にページパラメータを再同期",
    "ko": "요청 전송 전 페이지 매개변수 재동기화",
    "es": "Resincronizar parámetros de página antes de enviar",
    "fr": "Resynchroniser les paramètres de page avant l'envoi",
    "de": "Seitenparameter vor dem Senden neu synchronisieren"
  },
  "发起 agx 对话（加 -i 可直接进入交互 TUI）": {
    "en": "Send a chat prompt to agx (add -i for interactive TUI)",
    "ja": "agx チャットを実行（-i で対話型 TUI を起動）",
    "ko": "agx 대화 요청 전송 (-i 옵션으로 대화형 TUI 진입)",
    "es": "Iniciar chat con agx (añade -i para TUI interactiva)",
    "fr": "Lancer une discussion agx (ajoutez -i pour le TUI interactif)",
    "de": "agx-Chat senden (-i für interaktives TUI)"
  },
  "发送给 Agent 的提示词文本（传 - 或留空可从标准输入管道读取）": {
    "en": "Prompt text sent to Agent (pass `-` or omit to read from stdin pipe)",
    "ja": "Agent に送るプロンプト（`-` または省略時は標準入力パイプから読込）",
    "ko": "Agent에 보낼 프롬프트 텍스트 (`-` 또는 생략 시 stdin 파이프에서 읽기)",
    "es": "Texto del prompt para el Agent (pasa `-` o déjalo vacío para leer de stdin)",
    "fr": "Texte du prompt envoyé à l'Agent (`-` ou vide pour lire depuis stdin)",
    "de": "Prompt-Text an den Agent (`-` oder leer lassen, um von stdin zu lesen)"
  },
  "只读列出本机检测到的浏览器 Profile 列表": {
    "en": "List detected local browser profiles (read-only)",
    "ja": "検出されたローカルブラウザのプロファイル一覧を表示（読取専用）",
    "ko": "감지된 로컬 브라우저 프로필 목록 조회 (읽기 전용)",
    "es": "Listar perfiles de navegador local detectados (solo lectura)",
    "fr": "Lister les profils de navigateur local détectés (lecture seule)",
    "de": "Erkannte lokale Browser-Profile auflisten (schreibgeschützt)"
  },
  "只读列出账号在 Gemini 网页版中的历史聊天列表（支持关键字过滤与分页游标）。": {
    "en": "List Gemini Web conversation history on the account (read-only; supports keyword filtering and pagination cursor).",
    "ja": "Gemini Web 版の会話履歴一覧を読取専用で取得します（キーワード検索・ページネーション対応）。",
    "ko": "계정의 Gemini 웹 대화 기록 목록을 읽기 전용으로 조회합니다 (키워드 필터 및 페이지 커서 지원).",
    "es": "Lista en modo solo lectura el historial de chats de Gemini Web de la cuenta (admite filtro por palabra clave y cursor de paginación).",
    "fr": "Liste en lecture seule l'historique des conversations Gemini Web du compte (filtrage par mot-clé et pagination pris en charge).",
    "de": "Listet den Gemini-Web-Gesprächsverlauf des Kontos schreibgeschützt auf (unterstützt Suchfilter und Seiten-Cursor)."
  },
  "只读查询异步任务进度与结果（状态：running / needs_input / needs_approval / completed / failed / cancelled）；不传 task_id 则列出近期本地任务。": {
    "en": "Query async task progress and result (read-only; statuses: `running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`); omit `task_id` to list recent local tasks.",
    "ja": "非同期タスクの進捗と結果を読取専用で照会します（状態: `running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`）。`task_id` 省略時は最近のローカルタスク一覧を返します。",
    "ko": "비동기 작업 진행 상태와 결과를 읽기 전용으로 조회합니다 (상태: `running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`). `task_id` 생략 시 최근 로컬 작업 목록을 반환합니다.",
    "es": "Consulta el progreso y resultado de una tarea asíncrona (solo lectura; estados: `running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`); sin `task_id` lista las tareas recientes.",
    "fr": "Consulte en lecture seule l'état et le résultat d'une tâche asynchrone (`running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`) ; sans `task_id`, liste les tâches locales récentes.",
    "de": "Fragt Fortschritt und Ergebnis asynchroner Aufgaben schreibgeschützt ab (`running` / `needs_input` / `needs_approval` / `completed` / `failed` / `cancelled`); ohne `task_id` werden aktuelle lokale Aufgaben gelistet."
  },
  "只读检查本机 agx（Gemini 网页版 Agent）登录状态、Cookie 健康度、默认配置与账号实时可用模型清单。": {
    "en": "Check local agx (Gemini Web Agent) login status, cookie health, default settings, and live available models on the account (read-only).",
    "ja": "ローカル agx（Gemini Web Agent）のログイン状態、Cookie 健全性、既定設定、アカウントの利用可能モデル一覧を読取専用で確認します。",
    "ko": "로컬 agx(Gemini 웹 Agent)의 로그인 상태, Cookie 상태, 기본 설정 및 계정 실시간 사용 가능 모델 목록을 읽기 전용으로 확인합니다.",
    "es": "Comprueba en modo solo lectura el estado de sesión de agx (Gemini Web Agent), salud de cookies, configuración por defecto y modelos disponibles.",
    "fr": "Vérifie en lecture seule l'état de connexion agx (Gemini Web Agent), la santé des cookies, la configuration par défaut et les modèles disponibles.",
    "de": "Prüft schreibgeschützt den lokalen agx-Anmeldestatus (Gemini Web Agent), Cookie-Zustand, Standardkonfiguration und verfügbare Live-Modelle."
  },
  "只读读取指定 Gemini 网页历史对话内容、父坐标、代码块与交互卡片（支持 c_xxx、网页 URL 或 share.gemini.google 分享短链）。": {
    "en": "Read a Gemini Web conversation's turns, parent coordinates, code blocks, and interactive cards (read-only; accepts `c_xxx`, web URL, or `share.gemini.google` link).",
    "ja": "指定した Gemini Web 会話の履歴内容・親座標・コードブロック・対話カードを読取専用で取得します（`c_xxx`・Web URL・`share.gemini.google` 共有リンク対応）。",
    "ko": "지정한 Gemini 웹 대화의 내용, 부모 좌표, 코드 블록 및 대화형 카드를 읽기 전용으로 읽습니다 (`c_xxx`, 웹 URL 또는 `share.gemini.google` 공유 링크 지원).",
    "es": "Lee en modo solo lectura el contenido, coordenadas padre, bloques de código y tarjetas interactivas de una conversación de Gemini Web (`c_xxx`, URL o enlace `share.gemini.google`).",
    "fr": "Lit en lecture seule le contenu, les coordonnées parentes, les blocs de code et les cartes interactives d'une conversation Gemini Web (`c_xxx`, URL ou lien `share.gemini.google`).",
    "de": "Liest schreibgeschützt Verlauf, Elternkoordinaten, Codeblöcke und interaktive Karten einer Gemini-Web-Konversation (`c_xxx`, Web-URL oder `share.gemini.google`-Link)."
  },
  "可复现 curl 命令（敏感值已占位）:": {
    "en": "Reproducible curl command (secrets redacted):"
  },
  "可用": {
    "en": "available",
    "ja": "利用可能",
    "ko": "사용 가능",
    "es": "disponible",
    "fr": "disponible",
    "de": "verfügbar"
  },
  "可用 (": {
    "en": "available ("
  },
  "可用 (SAPISIDHASH 来源:": {
    "en": "available (SAPISIDHASH source:"
  },
  "可用模型列表 (CLI 与 Vertex AI 网关)": {
    "en": "Available Models (CLI & Vertex AI Gateway)",
    "ja": "利用可能モデル一覧 (CLI & Vertex AI ゲートウェイ)",
    "ko": "사용 가능 모델 목록 (CLI 및 Vertex AI 게이트웨이)",
    "es": "Modelos disponibles (CLI y pasarela Vertex AI)",
    "fr": "Modèles disponibles (CLI & passerelle Vertex AI)",
    "de": "Verfügbare Modelle (CLI & Vertex-AI-Gateway)"
  },
  "可选: auto / plain / raw": {
    "en": "Options: auto / plain / raw",
    "ja": "選択可: auto / plain / raw",
    "ko": "선택 가능: auto / plain / raw",
    "es": "Opciones: auto / plain / raw",
    "fr": "Options : auto / plain / raw",
    "de": "Optionen: auto / plain / raw"
  },
  "可选: auto / remy / janus / vesper / chat": {
    "en": "Options: auto / remy / janus / vesper / chat",
    "ja": "選択可: auto / remy / janus / vesper / chat",
    "ko": "선택 가능: auto / remy / janus / vesper / chat",
    "es": "Opciones: auto / remy / janus / vesper / chat",
    "fr": "Options : auto / remy / janus / vesper / chat",
    "de": "Optionen: auto / remy / janus / vesper / chat"
  },
  "可选: expanded / compact / off / on": {
    "en": "Options: expanded / compact / off / on",
    "ja": "選択可: expanded / compact / off / on",
    "ko": "선택 가능: expanded / compact / off / on",
    "es": "Opciones: expanded / compact / off / on",
    "fr": "Options : expanded / compact / off / on",
    "de": "Optionen: expanded / compact / off / on"
  },
  "可选: http / webchannel": {
    "en": "Options: http / webchannel",
    "ja": "選択可: http / webchannel",
    "ko": "선택 가능: http / webchannel",
    "es": "Opciones: http / webchannel",
    "fr": "Options : http / webchannel",
    "de": "Optionen: http / webchannel"
  },
  "可选后续方向：": {
    "en": "Suggested next directions:",
    "ja": "次の候補アクション：",
    "ko": "선택 가능한 후속 방향:",
    "es": "Posibles siguientes pasos:",
    "fr": "Pistes suivantes suggérées :",
    "de": "Vorgeschlagene nächste Schritte:"
  },
  "可选：Agent 子模式": {
    "en": "Optional: Agent sub-mode",
    "ja": "任意: Agent サブモード",
    "ko": "선택: Agent 하위 모드",
    "es": "Opcional: submodo de Agent",
    "fr": "Optionnel : sous-mode Agent",
    "de": "Optional: Agent-Untermodus"
  },
  "可选：Agent 子模式（auto 自动检测 / remy 标准沙盒 / janus 设备操控 / vesper / chat 普通网页对话）": {
    "en": "Optional: Agent sub-mode (auto detect / remy standard sandbox / janus device control / vesper / chat standard web chat)",
    "ja": "任意: Agent サブモード（auto 自動検出 / remy 標準サンドボックス / janus デバイス操作 / vesper / chat 通常Webチャット）",
    "ko": "선택: Agent 하위 모드 (auto 자동 감지 / remy 표준 샌드박스 / janus 기기 제어 / vesper / chat 일반 웹 채팅)",
    "es": "Opcional: submodo de Agent (auto / remy sandbox estándar / janus / vesper / chat web estándar)",
    "fr": "Optionnel : sous-mode Agent (auto / remy sandbox standard / janus / vesper / chat web standard)",
    "de": "Optional: Agent-Untermodus (auto / remy Standard-Sandbox / janus / vesper / chat Web-Chat)"
  },
  "可选：上一页返回的 next_page_token": {
    "en": "Optional: `next_page_token` returned from the previous page",
    "ja": "任意: 前ページから返された `next_page_token`",
    "ko": "선택: 이전 페이지에서 반환된 `next_page_token`",
    "es": "Opcional: `next_page_token` devuelto por la página anterior",
    "fr": "Optionnel : `next_page_token` renvoyé par la page précédente",
    "de": "Optional: `next_page_token` der vorherigen Seite"
  },
  "可选：主 Agent 在本地工作区读取的相关代码片段、diff 或命令输出": {
    "en": "Optional: relevant local workspace code snippets, diffs, or command outputs gathered by the host agent",
    "ja": "任意: メインエージェントがローカルワークスペースで取得した関連コード断片・diff・コマンド出力",
    "ko": "선택: 호스트 에이전트가 로컬 워크스페이스에서 읽은 관련 코드 조각, diff 또는 명령 출력",
    "es": "Opcional: fragmentos de código, diffs o salidas de comandos locales recopilados por el agente principal",
    "fr": "Optionnel : extraits de code, diffs ou sorties locales collectés par l'agent principal",
    "de": "Optional: relevante lokale Codeausschnitte, Diffs oder Befehlsausgaben des Host-Agenten"
  },
  "可选：从普通会话中途切入 MCP 转发模式时，首轮附带的此前历史对话摘要（已建连后自动忽略防重复）": {
    "en": "Optional: summary of prior conversation turns when switching into MCP relay mid-session (ignored automatically once bound)",
    "ja": "任意: 会話途中から MCP 転送に切り替える際の直前までの要約（接続確立後は重複防止のため自動無視）",
    "ko": "선택: 일반 대화 도중 MCP 전달 모드로 전환할 때 첫 턴에 첨부할 이전 대화 요약 (연결 후 중복 방지를 위해 자동 무시)",
    "es": "Opcional: resumen de turnos previos al activar el reenvío MCP a mitad de sesión (se ignora tras vincularse)",
    "fr": "Optionnel : résumé des tours précédents lors du basculement en relais MCP en cours de session (ignoré ensuite)",
    "de": "Optional: Zusammenfassung bisheriger Runden beim Wechsel ins MCP-Relay mitten in der Sitzung (danach ignoriert)"
  },
  "可选：任务 ID；省略时列出近期任务摘要": {
    "en": "Optional: task ID; omit to list recent task summaries",
    "ja": "任意: タスク ID（省略時は最近のタスク要約を一覧表示）",
    "ko": "선택: 작업 ID (생략 시 최근 작업 요약 목록 표시)",
    "es": "Opcional: ID de tarea; omitir para listar tareas recientes",
    "fr": "Optionnel : ID de tâche ; omettre pour lister les tâches récentes",
    "de": "Optional: Task-ID; weglassen, um aktuelle Aufgaben aufzulisten"
  },
  "可选：传输通道": {
    "en": "Optional: transport channel",
    "ja": "任意: 通信チャネル",
    "ko": "선택: 전송 채널",
    "es": "Opcional: canal de transporte",
    "fr": "Optionnel : canal de transport",
    "de": "Optional: Transportkanal"
  },
  "可选：切换或覆盖思考强度（auto / low / medium / high / max）": {
    "en": "Optional: switch or override thinking effort (auto / low / medium / high / max)",
    "ja": "任意: 思考強度を切り替えまたは上書き（auto / low / medium / high / max）",
    "ko": "선택: 사고 강도 전환 또는 재정의 (auto / low / medium / high / max)",
    "es": "Opcional: cambiar o sobrescribir intensidad de pensamiento (auto / low / medium / high / max)",
    "fr": "Optionnel : changer ou remplacer l'intensité de réflexion (auto / low / medium / high / max)",
    "de": "Optional: Denkintensität wechseln oder überschreiben (auto / low / medium / high / max)"
  },
  "可选：切换或覆盖本会话的 MCP 模型（carbon / neon / hydrogen / auto）": {
    "en": "Optional: switch or override the MCP model for this session (carbon / neon / hydrogen / auto)",
    "ja": "任意: このセッションの MCP モデルを切替・上書き（carbon / neon / hydrogen / auto）",
    "ko": "선택: 현재 세션의 MCP 모델 전환 또는 재정의 (carbon / neon / hydrogen / auto)",
    "es": "Opcional: cambiar o sobrescribir el modelo MCP de esta sesión (carbon / neon / hydrogen / auto)",
    "fr": "Optionnel : changer ou remplacer le modèle MCP de cette session (carbon / neon / hydrogen / auto)",
    "de": "Optional: MCP-Modell dieser Sitzung wechseln oder überschreiben (carbon / neon / hydrogen / auto)"
  },
  "可选：同步更新该会话的持久转发开关状态": {
    "en": "Optional: also update the persistent relay toggle state for this session",
    "ja": "任意: このセッションの永続転送オン/オフ状態も同時に更新",
    "ko": "선택: 해당 세션의 영구 전달 토글 상태도 함께 업데이트",
    "es": "Opcional: actualizar también el estado persistente del reenvío en esta sesión",
    "fr": "Optionnel : mettre à jour simultanément l'état persistant du relais pour cette session",
    "de": "Optional: persistenten Relay-Schalter dieser Sitzung gleichzeitig aktualisieren"
  },
  "可选：启动后短暂等待秒数（0 表示立即异步返回，>0 可让短任务一次拿结果）": {
    "en": "Optional: seconds to wait after starting (0 returns immediately async; >0 lets fast tasks complete in one call)",
    "ja": "任意: 起動後の待機秒数（0 で即時非同期返却、>0 で短時間タスクの結果を1回で取得）",
    "ko": "선택: 시작 후 대기 초 (0은 즉시 비동기 반환, >0은 짧은 작업 결과를 한 번에 수신)",
    "es": "Opcional: segundos de espera tras iniciar (0 retorna asíncrono de inmediato; >0 obtiene tareas cortas en una llamada)",
    "fr": "Optionnel : secondes d'attente après lancement (0 = retour asynchrone immédiat ; >0 = résultat direct pour tâches courtes)",
    "de": "Optional: Wartezeit in Sekunden nach Start (0 = sofort asynchron; >0 liefert kurze Aufgaben in einem Aufruf)"
  },
  "可选：将当前转发会话绑定到指定 Gemini 网页会话（c_xxx、URL 或分享短链）": {
    "en": "Optional: bind this relay session to a specific Gemini Web conversation (`c_xxx`, URL, or share link)",
    "ja": "任意: 現在の転送セッションを指定した Gemini Web 会話（`c_xxx`・URL・共有リンク）に紐付け",
    "ko": "선택: 현재 전달 세션을 지정한 Gemini 웹 대화(`c_xxx`, URL 또는 공유 링크)에 바인딩",
    "es": "Opcional: vincular esta sesión de reenvío a una conversación de Gemini Web (`c_xxx`, URL o enlace compartido)",
    "fr": "Optionnel : lier cette session de relais à une conversation Gemini Web (`c_xxx`, URL ou lien partagé)",
    "de": "Optional: diese Relay-Sitzung an eine Gemini-Web-Konversation binden (`c_xxx`, URL oder Share-Link)"
  },
  "可选：开启(true)或关闭(false)当前宿主会话的 Subagent 自动转发钩子": {
    "en": "Optional: enable (`true`) or disable (`false`) the Subagent auto-forwarding hook for this host session",
    "ja": "任意: 現在のホストセッションの Subagent 自動転送フックを有効化(`true`)/無効化(`false`)",
    "ko": "선택: 현재 호스트 세션의 Subagent 자동 전달 훅 켜기(`true`) 또는 끄기(`false`)",
    "es": "Opcional: activar (`true`) o desactivar (`false`) el hook de reenvío Subagent de esta sesión",
    "fr": "Optionnel : activer (`true`) ou désactiver (`false`) le hook de relais Subagent de la session hôte",
    "de": "Optional: Subagent-Auto-Forwarding-Hook dieser Host-Sitzung aktivieren (`true`) oder deaktivieren (`false`)"
  },
  "可选：思考强度（auto / low / medium / high / max）": {
    "en": "Optional: thinking effort (auto / low / medium / high / max)",
    "ja": "任意: 思考強度（auto / low / medium / high / max）",
    "ko": "선택: 사고 강도 (auto / low / medium / high / max)",
    "es": "Opcional: intensidad de pensamiento (auto / low / medium / high / max)",
    "fr": "Optionnel : intensité de réflexion (auto / low / medium / high / max)",
    "de": "Optional: Denkintensität (auto / low / medium / high / max)"
  },
  "可选：按标题或会话 ID 子串过滤": {
    "en": "Optional: filter by conversation title or ID substring",
    "ja": "任意: タイトルまたはセッション ID の部分文字列で絞り込み",
    "ko": "선택: 제목 또는 세션 ID 부분 문자열로 필터링",
    "es": "Opcional: filtrar por subcadena de título o ID de sesión",
    "fr": "Optionnel : filtrer par sous-chaîne du titre ou de l'ID",
    "de": "Optional: nach Titel- oder Sitzungs-ID-Teilstring filtern"
  },
  "可选：搜索关键字、会话 ID、网页 URL 或分享短链": {
    "en": "Optional: search keyword, conversation ID, web URL, or share link",
    "ja": "任意: 検索キーワード・セッション ID・Web URL・共有リンク",
    "ko": "선택: 검색 키워드, 세션 ID, 웹 URL 또는 공유 링크",
    "es": "Opcional: palabra clave, ID de sesión, URL web o enlace compartido",
    "fr": "Optionnel : mot-clé, ID de session, URL web ou lien de partage",
    "de": "Optional: Suchbegriff, Sitzungs-ID, Web-URL oder Share-Link"
  },
  "可选：是否同时写入全局默认模型配置": {
    "en": "Optional: whether to also persist as the global default model configuration",
    "ja": "任意: グローバル既定モデル設定にも同時保存するか",
    "ko": "선택: 전역 기본 모델 설정에도 함께 저장할지 여부",
    "es": "Opcional: guardar también como configuración global predeterminada",
    "fr": "Optionnel : enregistrer également comme modèle global par défaut",
    "de": "Optional: gleichzeitig als globale Standardmodellkonfiguration speichern"
  },
  "可选：模型代号（carbon / neon / hydrogen / auto），默认沿用 agx 全局配置": {
    "en": "Optional: model alias (`carbon` / `neon` / `hydrogen` / `auto`); defaults to agx global configuration",
    "ja": "任意: モデル名（`carbon` / `neon` / `hydrogen` / `auto`）。既定は agx グローバル設定",
    "ko": "선택: 모델 별칭 (`carbon` / `neon` / `hydrogen` / `auto`), 기본값은 agx 전역 설정",
    "es": "Opcional: alias de modelo (`carbon` / `neon` / `hydrogen` / `auto`); por defecto usa la configuración global",
    "fr": "Optionnel : alias du modèle (`carbon` / `neon` / `hydrogen` / `auto`) ; config globale agx par défaut",
    "de": "Optional: Modell-Alias (`carbon` / `neon` / `hydrogen` / `auto`); Standard ist die globale agx-Konfiguration"
  },
  "可选：清空已绑定的远端 conversation_id 以开启新上下文（保留当前所选模型）": {
    "en": "Optional: clear the bound remote `conversation_id` to start a fresh context (keeps selected model)",
    "ja": "任意: 紐付け済みのリモート `conversation_id` をクリアして新規文脈を開始（選択モデルは維持）",
    "ko": "선택: 바인딩된 원격 `conversation_id`를 비워 새 컨텍스트 시작 (선택된 모델 유지)",
    "es": "Opcional: limpiar `conversation_id` remoto vinculado para iniciar nuevo contexto (conserva el modelo)",
    "fr": "Optionnel : effacer le `conversation_id` distant lié pour démarrer un nouveau contexte (conserve le modèle)",
    "de": "Optional: gebundene entfernte `conversation_id` zurücksetzen für neuen Kontext (Modell bleibt erhalten)"
  },
  "可选：直接粘贴的 Cookie 或 cURL 文本": {
    "en": "Optional: directly pasted Cookie or cURL string",
    "ja": "任意: 直接貼り付けた Cookie または cURL 文字列",
    "ko": "선택: 직접 붙여넣은 Cookie 또는 cURL 텍스트",
    "es": "Opcional: texto Cookie o cURL pegado directamente",
    "fr": "Optionnel : texte Cookie ou cURL collé directement",
    "de": "Optional: direkt eingefügter Cookie- oder cURL-Text"
  },
  "可选：短暂等待秒数": {
    "en": "Optional: brief wait time in seconds",
    "ja": "任意: 短時間の待機秒数",
    "ko": "선택: 짧은 대기 시간(초)",
    "es": "Opcional: segundos de espera breve",
    "fr": "Optionnel : attente courte en secondes",
    "de": "Optional: kurze Wartezeit in Sekunden"
  },
  "可选：绑定允许调用的云端来源 IP 或 CIDR 网段（如 203.0.113.10/32）": {
    "en": "Optional: bind allowed caller source IP or CIDR subnet (e.g. 203.0.113.10/32)",
    "ja": "任意: 呼び出しを許可する送信元 IP または CIDR（例: 203.0.113.10/32）",
    "ko": "선택: 호출을 허용할 소스 IP 또는 CIDR 대역 바인딩 (예: 203.0.113.10/32)",
    "es": "Opcional: vincular IP de origen o red CIDR permitida (ej. 203.0.113.10/32)",
    "fr": "Optionnel : restreindre à une IP source ou plage CIDR (ex. 203.0.113.10/32)",
    "de": "Optional: erlaubte Quell-IP oder CIDR-Subnetz binden (z. B. 203.0.113.10/32)"
  },
  "可选：绑定接续指定网页会话（c_xxx、URL 或分享短链）": {
    "en": "Optional: bind and resume a specific Gemini Web conversation (`c_xxx`, URL, or share link)",
    "ja": "任意: 指定した Web セッション（`c_xxx`・URL・共有リンク）に紐付けて再開",
    "ko": "선택: 지정한 웹 대화(`c_xxx`, URL 또는 공유 링크)를 바인딩하여 이어하기",
    "es": "Opcional: vincular y retomar una sesión web específica (`c_xxx`, URL o enlace compartido)",
    "fr": "Optionnel : lier et reprendre une session web spécifique (`c_xxx`, URL ou lien partagé)",
    "de": "Optional: bestimmte Web-Konversation binden und fortsetzen (`c_xxx`, URL oder Share-Link)"
  },
  "可选：绑定负责本会话转发的常驻轻量 Subagent conversationId 以便后续轮次零开销复用": {
    "en": "Optional: bind the resident lightweight Subagent `conversationId` handling this session for zero-overhead reuse on follow-up turns",
    "ja": "任意: このセッションを担当する軽量 Subagent の `conversationId` を記録し、次ターン以降に再利用",
    "ko": "선택: 이 세션 전달을 담당하는 상주 경량 Subagent `conversationId`를 기록해 후속 턴에서 재사용",
    "es": "Opcional: registrar el `conversationId` del Subagent ligero residente para reutilizarlo en turnos siguientes",
    "fr": "Optionnel : associer le `conversationId` du Subagent léger résident pour réutilisation aux tours suivants",
    "de": "Optional: `conversationId` des zuständigen leichtgewichtigen Subagents für Folgerunden speichern"
  },
  "可选：续聊时热切换模型代号（carbon / neon / hydrogen / auto）": {
    "en": "Optional: hot-switch model alias when continuing (`carbon` / `neon` / `hydrogen` / `auto`)",
    "ja": "任意: 続行時にモデルを即時切替（`carbon` / `neon` / `hydrogen` / `auto`）",
    "ko": "선택: 이어하기 시 모델 별칭 즉시 전환 (`carbon` / `neon` / `hydrogen` / `auto`)",
    "es": "Opcional: cambiar modelo en caliente al continuar (`carbon` / `neon` / `hydrogen` / `auto`)",
    "fr": "Optionnel : changer de modèle à chaud lors de la reprise (`carbon` / `neon` / `hydrogen` / `auto`)",
    "de": "Optional: Modell beim Fortsetzen wechseln (`carbon` / `neon` / `hydrogen` / `auto`)"
  },
  "可选：续聊时覆盖思考强度（auto / low / medium / high / max）": {
    "en": "Optional: override thinking effort when continuing (auto / low / medium / high / max)",
    "ja": "任意: 続行時に思考強度を上書き（auto / low / medium / high / max）",
    "ko": "선택: 이어하기 시 사고 강도 재정의 (auto / low / medium / high / max)",
    "es": "Opcional: sobrescribir intensidad de pensamiento al continuar (auto / low / medium / high / max)",
    "fr": "Optionnel : remplacer l'intensité de réflexion à la reprise (auto / low / medium / high / max)",
    "de": "Optional: Denkintensität beim Fortsetzen überschreiben (auto / low / medium / high / max)"
  },
  "可选：续聊目标（c_xxx、网页 URL 或分享短链）": {
    "en": "Optional: conversation to continue (`c_xxx`, web URL, or share link)",
    "ja": "任意: 再開対象セッション（`c_xxx`・Web URL・共有リンク）",
    "ko": "선택: 이어갈 대상 대화 (`c_xxx`, 웹 URL 또는 공유 링크)",
    "es": "Opcional: conversación a continuar (`c_xxx`, URL web o enlace compartido)",
    "fr": "Optionnel : conversation à reprendre (`c_xxx`, URL web ou lien partagé)",
    "de": "Optional: fortzusetzende Konversation (`c_xxx`, Web-URL oder Share-Link)"
  },
  "可选：要切换的 MCP 模型（carbon / neon / hydrogen / auto / carbon-max / neon-xhigh 或 16 位 modeId）；省略时仅查询": {
    "en": "Optional: MCP model to switch to (`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` or 16-hex `modeId`); omit to query only",
    "ja": "任意: 切り替え先の MCP モデル（`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` または16桁 `modeId`）。省略時は照会のみ",
    "ko": "선택: 전환할 MCP 모델 (`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` 또는 16자리 `modeId`); 생략 시 조회만 수행",
    "es": "Opcional: modelo MCP a seleccionar (`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` o `modeId`); omitir para solo consultar",
    "fr": "Optionnel : modèle MCP cible (`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` ou `modeId`) ; omettre pour consulter",
    "de": "Optional: Ziel-MCP-Modell (`carbon` / `neon` / `hydrogen` / `auto` / `carbon-max` / `neon-xhigh` oder 16-Hex-`modeId`); ohne Angabe nur Abfrage"
  },
  "可选：要切换的思考强度（auto / low / medium / high / max）": {
    "en": "Optional: thinking effort to set (auto / low / medium / high / max)",
    "ja": "任意: 設定する思考強度（auto / low / medium / high / max）",
    "ko": "선택: 전환할 사고 강도 (auto / low / medium / high / max)",
    "es": "Opcional: intensidad de pensamiento a configurar (auto / low / medium / high / max)",
    "fr": "Optionnel : intensité de réflexion à définir (auto / low / medium / high / max)",
    "de": "Optional: einzustellende Denkintensität (auto / low / medium / high / max)"
  },
  "可选：覆盖 Agent 子模式": {
    "en": "Optional: override Agent sub-mode",
    "ja": "任意: Agent サブモードを上書き",
    "ko": "선택: Agent 하위 모드 재정의",
    "es": "Opcional: sobrescribir submodo de Agent",
    "fr": "Optionnel : remplacer le sous-mode Agent",
    "de": "Optional: Agent-Untermodus überschreiben"
  },
  "可选：覆盖传输通道": {
    "en": "Optional: override transport channel",
    "ja": "任意: 通信チャネルを上書き",
    "ko": "선택: 전송 채널 재정의",
    "es": "Opcional: sobrescribir canal de transporte",
    "fr": "Optionnel : remplacer le canal de transport",
    "de": "Optional: Transportkanal überschreiben"
  },
  "可选：覆盖本轮流式空闲超时秒数": {
    "en": "Optional: override stream idle timeout in seconds for this turn",
    "ja": "任意: このターンのストリーム無通信タイムアウト秒数を上書き",
    "ko": "선택: 이번 턴의 스트리밍 유휴 타임아웃(초) 재정의",
    "es": "Opcional: sobrescribir tiempo de espera inactivo del stream en segundos",
    "fr": "Optionnel : remplacer le délai d'inactivité du flux en secondes",
    "de": "Optional: Stream-Idle-Timeout in Sekunden für diese Runde überschreiben"
  },
  "可选：记录执行本次转发的 Subagent conversationId，供宿主下一轮通过 send_message 复用": {
    "en": "Optional: record the Subagent `conversationId` executing this relay so the host can wake it via `send_message` next turn",
    "ja": "任意: 今回の転送を実行する Subagent の `conversationId` を記録し、次ターンで `send_message` 再利用を可能にする",
    "ko": "선택: 이번 전달을 수행하는 Subagent `conversationId`를 기록하여 다음 턴에 `send_message`로 재사용",
    "es": "Opcional: registrar el `conversationId` del Subagent que ejecuta este reenvío para reutilizarlo vía `send_message`",
    "fr": "Optionnel : enregistrer le `conversationId` du Subagent exécutant ce relais pour réutilisation via `send_message`",
    "de": "Optional: `conversationId` des ausführenden Subagents speichern, um ihn per `send_message` wiederzuverwenden"
  },
  "可选：重置远端上下文并开启全新会话": {
    "en": "Optional: reset remote context and start a brand-new conversation",
    "ja": "任意: リモート文脈をリセットして新規セッションを開始",
    "ko": "선택: 원격 컨텍스트를 초기화하고 새 세션 시작",
    "es": "Opcional: reiniciar contexto remoto e iniciar nueva conversación",
    "fr": "Optionnel : réinitialiser le contexte distant et démarrer une nouvelle session",
    "de": "Optional: entfernten Kontext zurücksetzen und neue Sitzung starten"
  },
  "可选：长轮询等待秒数（最多 25s）": {
    "en": "Optional: long-poll wait seconds (max 25s)",
    "ja": "任意: ロングポーリング待機秒数（最大 25秒）",
    "ko": "선택: 롱 폴링 대기 시간(초, 최대 25초)",
    "es": "Opcional: segundos de espera long-poll (máx. 25 s)",
    "fr": "Optionnel : attente long-poll en secondes (max 25 s)",
    "de": "Optional: Long-Polling-Wartezeit in Sekunden (max. 25 s)"
  },
  "可逗号多选，如 1,2": {
    "en": "comma-separated for multi-select, e.g. 1,2",
    "ja": "カンマ区切りで複数選択可（例: 1,2）",
    "ko": "쉼표로 복수 선택 가능 (예: 1,2)",
    "es": "separados por comas para selección múltiple, ej. 1,2",
    "fr": "séparés par des virgules pour choix multiple, ex. 1,2",
    "de": "Mehrfachauswahl mit Komma, z. B. 1,2"
  },
  "同时列出非 Agent 的全部 Gemini 会话": {
    "en": "Include all regular non-Agent Gemini conversations as well",
    "ja": "Agent 以外の通常の全 Gemini 会話もあわせて表示",
    "ko": "Agent 외의 일반 Gemini 대화도 모두 함께 표시",
    "es": "Incluir también todas las conversaciones estándar de Gemini",
    "fr": "Inclure également toutes les conversations Gemini non-Agent",
    "de": "Auch alle regulären Nicht-Agent-Gemini-Sitzungen auflisten"
  },
  "同时确保本地 `agx gateway` 后台守护进程已启动": {
    "en": "Also ensure the local `agx gateway` background daemon is running",
    "ja": "ローカル `agx gateway` バックグラウンドデーモンの起動も同時に保証",
    "ko": "로컬 `agx gateway` 백그라운드 데몬이 실행 중인지 함께 보장",
    "es": "Asegurar también que el demonio local `agx gateway` esté activo",
    "fr": "S'assurer également que le démon local `agx gateway` est démarré",
    "de": "Gleichzeitig sicherstellen, dass der lokale `agx gateway`-Daemon läuft"
  },
  "同时重新生成 192-bit 隐藏能力路径前缀": {
    "en": "Also regenerate the 192-bit secret capability path prefix",
    "ja": "192-bit 隠しパスプレフィックスも同時に再生成",
    "ko": "192비트 비밀 경로 접두사도 함께 재생성",
    "es": "Regenerar también el prefijo de ruta oculta de 192 bits",
    "fr": "Régénérer également le préfixe de sous-chemin secret de 192 bits",
    "de": "192-Bit-Geheimpfadpräfix ebenfalls neu generieren"
  },
  "同步失败": {
    "en": "Sync Failed",
    "ja": "同期失敗",
    "ko": "동기화 실패",
    "es": "Error de sincronización",
    "fr": "Échec de synchronisation",
    "de": "Synchronisierung fehlgeschlagen"
  },
  "同步成功": {
    "en": "Sync Succeeded",
    "ja": "同期完了",
    "ko": "동기화 완료",
    "es": "Sincronización completada",
    "fr": "Synchronisation réussie",
    "de": "Synchronisierung erfolgreich"
  },
  "同步报告中显示明文令牌": {
    "en": "Show unmasked tokens in sync report",
    "ja": "同期レポートに平文トークンを表示",
    "ko": "동기화 보고서에 평문 토큰 표시",
    "es": "Mostrar tokens sin máscara en el informe de sincronización",
    "fr": "Afficher les jetons en clair dans le rapport de synchronisation",
    "de": "Unmaskierte Tokens im Synchronisationsbericht anzeigen"
  },
  "同步等待秒数（默认 25s，短中任务单次调用直出回复）": {
    "en": "Synchronous wait seconds (default: 25s; short/medium tasks return directly in one call)",
    "ja": "同期待機秒数（既定: 25秒。短〜中程度のタスクは1回の呼び出しで直接完了）",
    "ko": "동기 대기 시간(초, 기본 25초; 짧거나 중간 길이 작업은 단일 호출로 즉시 응답 반환)",
    "es": "Segundos de espera síncrona (por defecto 25 s; tareas cortas/medias responden en una llamada)",
    "fr": "Attente synchrone en secondes (défaut : 25 s ; réponse directe en un appel pour tâches courtes)",
    "de": "Synchrone Wartezeit in Sekunden (Standard: 25 s; kurze/mittlere Aufgaben antworten direkt)"
  },
  "同步缓存: 尚未初始化（请运行 `agx login` 完成首次同步）": {
    "en": "Sync cache: not initialized yet (run `agx login` to complete initial sync)",
    "ja": "同期キャッシュ: 未初期化（`agx login` を実行して初回同期してください）",
    "ko": "동기화 캐시: 아직 초기화되지 않음 (`agx login`을 실행해 첫 동기화를 완료하세요)",
    "es": "Caché de sincronización: no inicializada (ejecuta `agx login` para sincronizar)",
    "fr": "Cache de synchro : non initialisé (exécutez `agx login` pour la synchronisation initiale)",
    "de": "Sync-Cache: noch nicht initialisiert (`agx login` für die Erstsynchronisierung ausführen)"
  },
  "后可直接零参数使用 google-genai SDK):": {
    "en": " to use google-genai SDK with zero arguments):"
  },
  "后台 Worker 进程已非正常退出。": {
    "en": "Background worker process exited unexpectedly."
  },
  "后台任务流式空闲超时秒数（默认 600，持续收到思考或正文期间自动续期）": {
    "en": "Background task stream idle timeout in seconds (default: 600; auto-renews while receiving thoughts or text)",
    "ja": "バックグラウンドタスクのストリーム無通信タイムアウト秒数（既定: 600、思考・本文受信中は自動延長）",
    "ko": "백그라운드 작업 스트리밍 유휴 타임아웃(초, 기본 600; 사고 과정 또는 본문 수신 중 자동 연장)",
    "es": "Tiempo máximo de inactividad del stream en segundo plano en segundos (por defecto 600; se renueva al recibir datos)",
    "fr": "Délai d'inactivité du flux en arrière-plan en secondes (défaut : 600 ; renouvelé tant que le flux progresse)",
    "de": "Hintergrund-Stream-Idle-Timeout in Sekunden (Standard: 600; verlängert sich bei aktiven Frames automatisch)"
  },
  "后台刷新页面配置、XSRF 与实时模型": {
    "en": "Refresh page config, XSRF token, and live models in background",
    "ja": "ページ設定・XSRF・利用可能モデルをバックグラウンド更新",
    "ko": "페이지 설정, XSRF 및 실시간 모델을 백그라운드에서 갱신",
    "es": "Actualizar configuración de página, XSRF y modelos en segundo plano",
    "fr": "Actualiser en arrière-plan la config page, le XSRF et les modèles",
    "de": "Seitenkonfiguration, XSRF und Live-Modelle im Hintergrund aktualisieren"
  },
  "后台守护模式运行（写入 gateway.pid 与 gateway.log）": {
    "en": "Run as background daemon (writes gateway.pid and gateway.log)",
    "ja": "バックグラウンドデーモンとして実行（gateway.pid と gateway.log を出力）",
    "ko": "백그라운드 데몬 모드로 실행 (gateway.pid 및 gateway.log 기록)",
    "es": "Ejecutar como demonio en segundo plano (escribe gateway.pid y gateway.log)",
    "fr": "Exécuter en démon d'arrière-plan (écrit gateway.pid et gateway.log)",
    "de": "Als Hintergrund-Daemon starten (schreibt gateway.pid und gateway.log)"
  },
  "后台流式空闲超时秒数": {
    "en": "Background stream idle timeout in seconds",
    "ja": "バックグラウンドストリーム無通信タイムアウト秒数",
    "ko": "백그라운드 스트리밍 유휴 타임아웃(초)",
    "es": "Tiempo de espera de inactividad del stream en segundos",
    "fr": "Délai d'inactivité du flux en secondes",
    "de": "Hintergrund-Stream-Idle-Timeout in Sekunden"
  },
  "向 Gemini 网页版 Agent/云端容器异步派发任务或续聊，立即返回 task_id（兼容长程 Carbon Deep Think，不受短超时或 stdio 进程回收影响）。": {
    "en": "Dispatch an asynchronous task or follow-up turn to Gemini Web Agent / cloud sandbox and immediately return `task_id` (built for long-running Carbon Deep Think without short-timeout or stdio lifecycle drops).",
    "ja": "Gemini Web Agent / クラウドコンテナへ非同期タスクや続行メッセージを送信し、即座に `task_id` を返します（長時間 Carbon Deep Think 対応、短いタイムアウトの影響を受けません）。",
    "ko": "Gemini 웹 Agent/클라우드 컨테이너에 비동기 작업 또는 후속 대화를 전달하고 즉시 `task_id`를 반환합니다 (장시간 Carbon Deep Think 호환, 짧은 타임아웃 영향 없음).",
    "es": "Envía de forma asíncrona una tarea o turno a Gemini Web Agent y devuelve `task_id` al instante (compatible con Carbon Deep Think de larga duración).",
    "fr": "Envoie de manière asynchrone une tâche ou un message à Gemini Web Agent et renvoie immédiatement `task_id` (adapté aux longs raisonnements Carbon Deep Think).",
    "de": "Startet asynchron eine Aufgabe oder Folgerunde im Gemini Web Agent / Cloud-Container und gibt sofort `task_id` zurück (ideal für lange Carbon-Deep-Think-Läufe)."
  },
  "启动 TUI 时自动一并拉起本地 Vertex AI 兼容网关": {
    "en": "Automatically start the local Vertex AI-compatible gateway when launching TUI",
    "ja": "TUI 起動時にローカル Vertex AI 互換ゲートウェイも同時起動",
    "ko": "TUI 실행 시 로컬 Vertex AI 호환 게이트웨이 자동 함께 시작",
    "es": "Iniciar automáticamente la pasarela local compatible con Vertex AI al abrir la TUI",
    "fr": "Démarrer automatiquement la passerelle locale compatible Vertex AI avec le TUI",
    "de": "Lokales Vertex-AI-kompatibles Gateway beim TUI-Start automatisch mitstarten"
  },
  "启动 Vertex AI 兼容 HTTP 网关": {
    "en": "Start Vertex AI-compatible HTTP gateway",
    "ja": "Vertex AI 互換 HTTP ゲートウェイを起動",
    "ko": "Vertex AI 호환 HTTP 게이트웨이 시작",
    "es": "Iniciar pasarela HTTP compatible con Vertex AI",
    "fr": "Démarrer la passerelle HTTP compatible Vertex AI",
    "de": "Vertex-AI-kompatibles HTTP-Gateway starten"
  },
  "启动 Vertex AI 网关失败": {
    "en": "Failed to Start Vertex AI Gateway",
    "ja": "Vertex AI ゲートウェイ起動失敗",
    "ko": "Vertex AI 게이트웨이 시작 실패",
    "es": "Error al iniciar pasarela Vertex AI",
    "fr": "Échec du démarrage de la passerelle Vertex AI",
    "de": "Vertex-AI-Gateway konnte nicht gestartet werden"
  },
  "启动全屏交互 TUI（默认入口，含实时 Thinking 面板与 Vertex AI 网关控制）": {
    "en": "Launch full-screen interactive TUI (default entrypoint with live Thinking panel & Vertex AI gateway controls)",
    "ja": "フルスクリーン対話型 TUI を起動（既定エントリ、リアルタイム思考パネル＆Vertex AI ゲートウェイ制御付き）",
    "ko": "풀스크린 대화형 TUI 시작 (기본 진입점, 실시간 Thinking 패널 및 Vertex AI 게이트웨이 제어 포함)",
    "es": "Iniciar TUI interactiva a pantalla completa (entrada por defecto con panel Thinking en vivo y control Vertex AI)",
    "fr": "Lancer le TUI interactif plein écran (entrée par défaut avec panneau Thinking en direct et contrôle Vertex AI)",
    "de": "Interaktives Vollbild-TUI starten (Standardeinstieg mit Live-Thinking-Panel & Vertex-AI-Gateway-Steuerung)"
  },
  "启动加固型远程 HTTP/SSE MCP 网关（支持 --daemon 后台守护）": {
    "en": "Start hardened remote HTTP/SSE MCP gateway (supports `--daemon`)",
    "ja": "強化型リモート HTTP/SSE MCP ゲートウェイを起動（`--daemon` 対応）",
    "ko": "보안 강화 원격 HTTP/SSE MCP 게이트웨이 시작 (`--daemon` 백그라운드 지원)",
    "es": "Iniciar pasarela remota blindada HTTP/SSE MCP (soporta `--daemon`)",
    "fr": "Démarrer la passerelle distante durcie HTTP/SSE MCP (supporte `--daemon`)",
    "de": "Gehärtetes Remote-HTTP/SSE-MCP-Gateway starten (unterstützt `--daemon`)"
  },
  "启动卡片中显示完整明文 API Key": {
    "en": "Display unmasked plaintext API key in startup banner",
    "ja": "起動バナーに平文 API キー全体を表示",
    "ko": "시작 배너에 전체 평문 API Key 표시",
    "es": "Mostrar clave API completa sin máscara en la tarjeta de inicio",
    "fr": "Afficher la clé API complète en clair au démarrage",
    "de": "Vollständigen Klartext-API-Key im Startbanner anzeigen"
  },
  "启动本地 Vertex AI 兼容网关（可加端口号）": {
    "en": "Start local Vertex AI-compatible gateway (optional port)",
    "ja": "ローカル Vertex AI 互換ゲートウェイを起動（ポート指定可）",
    "ko": "로컬 Vertex AI 호환 게이트웨이 시작 (포트 지정 가능)",
    "es": "Iniciar pasarela local compatible con Vertex AI (puerto opcional)",
    "fr": "Démarrer la passerelle locale compatible Vertex AI (port optionnel)",
    "de": "Lokales Vertex-AI-kompatibles Gateway starten (Port optional)"
  },
  "启动标准 MCP Server（默认本地 Stdio；加 --http 启动加固型远程 HTTP/SSE 网关）": {
    "en": "Start standard MCP server (local stdio by default; add `--http` for hardened remote HTTP/SSE gateway)",
    "ja": "標準 MCP サーバーを起動（既定はローカル Stdio、`--http` で強化型リモート HTTP/SSE ゲートウェイを起動）",
    "ko": "표준 MCP 서버 시작 (기본 로컬 Stdio; `--http` 추가 시 보안 강화 원격 HTTP/SSE 게이트웨이 실행)",
    "es": "Iniciar servidor MCP estándar (stdio local por defecto; añade `--http` para pasarela remota blindada HTTP/SSE)",
    "fr": "Démarrer le serveur MCP standard (stdio local par défaut ; `--http` pour la passerelle HTTP/SSE durcie)",
    "de": "Standard-MCP-Server starten (lokales Stdio; mit `--http` gehärtetes Remote-HTTP/SSE-Gateway)"
  },
  "启用": {
    "en": "active",
    "ja": "有効",
    "ko": "활성",
    "es": "activo",
    "fr": "actif",
    "de": "aktiv"
  },
  "响应 154 操作确认卡的按钮文本（如 '允许' 或 '不允许'）": {
    "en": "Button label/value chosen on a 154 action confirmation card (e.g. 'Allow' / 'Deny' or exact card button)",
    "ja": "154 操作確認カードで選択するボタン値（カードが提示した選択肢）",
    "ko": "154 작업 확인 카드에 응답할 버튼 텍스트 (카드에 표시된 버튼 값)",
    "es": "Texto del botón para responder a la tarjeta de confirmación 154",
    "fr": "Libellé du bouton choisi pour la carte de confirmation 154",
    "de": "Button-Wert zur Beantwortung der 154-Bestätigungskarte"
  },
  "回滚移除配置:      agx connect opencode --remove": {
    "en": "Rollback & remove:      agx connect opencode --remove",
    "ja": "設定をロールバック削除: agx connect opencode --remove",
    "ko": "설정 롤백 및 제거:      agx connect opencode --remove",
    "es": "Revertir y eliminar:    agx connect opencode --remove",
    "fr": "Annuler et retirer :    agx connect opencode --remove",
    "de": "Konfig entfernen:       agx connect opencode --remove"
  },
  "回答 151 多题选择问卷的有序答案数组": {
    "en": "Ordered list of answers corresponding to the 151 multi-question questionnaire",
    "ja": "151 複数設問アンケートに対する順序付き回答配列",
    "ko": "151 다중 문항 설문에 대한 순서대로 정렬된 답변 배열",
    "es": "Lista ordenada de respuestas para el cuestionario 151",
    "fr": "Tableau ordonné des réponses au questionnaire 151",
    "de": "Geordnete Antwortliste für den 151-Fragebogen"
  },
  "在 Gemini MCP 转发通道内部列出可选模型（4 Carbon / 4 Neon / 4 Hydrogen / Auto）、热切换当前会话或全局的 MCP 模型与思考强度（auto..max）、开启/关闭持久转发态或重置远端会话上下文。": {
    "en": "List selectable models (`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`) inside the Gemini MCP relay, hot-switch session or global MCP model & thinking effort (`auto..max`), toggle persistent Subagent forwarding, or reset remote conversation context.",
    "ja": "Gemini MCP 転送チャネル内の選択可能モデル（`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`）の一覧表示、セッションまたはグローバルのモデル・思考強度（`auto..max`）の即時切替、永続転送のオン/オフ、リモート会話文脈のリセットを行います。",
    "ko": "Gemini MCP 전달 채널 내 선택 가능 모델(`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`) 조회, 현재 세션 또는 전역 MCP 모델·사고 강도(`auto..max`) 즉시 전환, 영구 전달 상태 온/오프 및 원격 대화 컨텍스트 초기화를 수행합니다.",
    "es": "Lista los modelos disponibles en el canal MCP de Gemini (`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`), cambia en caliente el modelo e intensidad (`auto..max`) de la sesión o global, activa/desactiva el reenvío o reinicia el contexto remoto.",
    "fr": "Liste les modèles disponibles dans le relais Gemini MCP (`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`), change à chaud le modèle et l'effort (`auto..max`), active/désactive le relais persistant ou réinitialise le contexte distant.",
    "de": "Listet verfügbare Modelle im Gemini-MCP-Relay (`4 Carbon` / `4 Neon` / `4 Hydrogen` / `Auto`), wechselt Sitzungs- oder globales Modell & Effort (`auto..max`), schaltet das persistente Relay um oder setzt den Remote-Kontext zurück."
  },
  "在输出中展示完整明文本地网关 API Key": {
    "en": "Show unmasked plaintext local gateway API key in output",
    "ja": "出力にローカルゲートウェイの平文 API キー全体を表示",
    "ko": "출력에 로컬 게이트웨이 전체 평문 API Key 표시",
    "es": "Mostrar clave API completa sin máscara de la pasarela local",
    "fr": "Afficher la clé API complète en clair de la passerelle locale",
    "de": "Vollständigen Klartext-API-Key des lokalen Gateways anzeigen"
  },
  "复制 Base URL 与 API Key 到系统剪贴板": {
    "en": "Copy Base URL and API key to system clipboard",
    "ja": "Base URL と API キーをシステムクリップボードにコピー",
    "ko": "Base URL과 API Key를 시스템 클립보드에 복사",
    "es": "Copiar Base URL y clave API al portapapeles del sistema",
    "fr": "Copier la Base URL et la clé API dans le presse-papiers",
    "de": "Base URL und API-Key in die Zwischenablage kopieren"
  },
  "复制最近一条回复，或 /copy <编号|code> 一键复制指定代码块": {
    "en": "Copy latest reply, or `/copy <index|code>` to copy a specific code block",
    "ja": "最新の回答をコピー、または `/copy <番号|code>` で指定コードブロックをコピー",
    "ko": "최근 응답 복사 또는 `/copy <번호|code>`로 특정 코드 블록 복사",
    "es": "Copiar última respuesta, o `/copy <núm|code>` para copiar un bloque de código",
    "fr": "Copier la dernière réponse, ou `/copy <n°|code>` pour un bloc de code précis",
    "de": "Letzte Antwort kopieren oder `/copy <Nr|code>` für einen bestimmten Codeblock"
  },
  "复制最近一次助手回复到系统剪贴板": {
    "en": "Copy latest assistant reply to system clipboard",
    "ja": "直近のアシスタント回答をシステムクリップボードにコピー",
    "ko": "최근 어시스턴트 응답을 시스템 클립보드에 복사",
    "es": "Copiar última respuesta del asistente al portapapeles",
    "fr": "Copier la dernière réponse de l'assistant dans le presse-papiers",
    "de": "Letzte Assistentenantwort in die Zwischenablage kopieren"
  },
  "复制最近一次回复，或 /copy <编号|code> 复制指定代码块": {
    "en": "Copy latest reply, or `/copy <index|code>` to copy a specific code block",
    "ja": "最新の回答をコピー、または `/copy <番号|code>` で指定コードブロックをコピー",
    "ko": "최근 응답 복사 또는 `/copy <번호|code>`로 지정 코드 블록 복사",
    "es": "Copiar última respuesta, o `/copy <núm|code>` para un bloque de código",
    "fr": "Copier la dernière réponse, ou `/copy <n°|code>` pour un bloc de code",
    "de": "Letzte Antwort kopieren oder `/copy <Nr|code>` für einen Codeblock"
  },
  "外部": {
    "en": "external",
    "ja": "外部",
    "ko": "외부",
    "es": "externo",
    "fr": "externe",
    "de": "extern"
  },
  "多轮会话走 field 72 (ZCb)": {
    "en": "Multi-turn conversation via field 72 (ZCb)"
  },
  "多选·空格勾选": {
    "en": "Multi-select · Space to toggle",
    "ja": "複数選択 · Space で切替",
    "ko": "복수 선택 · Space로 체크",
    "es": "Múltiple · Espacio marca",
    "fr": "Multiple · Espace cocher",
    "de": "Mehrfach · Leertaste wählen"
  },
  "如需切换端口请执行 `/gw start <新端口>`，或 `/gw stop` 停止。": {
    "en": "Run `/gw start <port>` to switch ports, or `/gw stop` to stop.",
    "ja": "ポート変更は `/gw start <新ポート>`、停止は `/gw stop` を実行してください。",
    "ko": "포트 변경은 `/gw start <새포트>`, 중지는 `/gw stop`을 실행하세요.",
    "es": "Usa `/gw start <puerto>` para cambiar de puerto o `/gw stop` para detener.",
    "fr": "Exécutez `/gw start <port>` pour changer de port ou `/gw stop` pour arrêter.",
    "de": "Portwechsel mit `/gw start <Port>`, beenden mit `/gw stop`."
  },
  "始终保留原始 Markdown": {
    "en": "Always keep raw Markdown",
    "ja": "常に生の Markdown を保持",
    "ko": "항상 원본 Markdown 유지",
    "es": "Conservar siempre Markdown original",
    "fr": "Toujours conserver le Markdown brut",
    "de": "Rohes Markdown immer beibehalten"
  },
  "子令牌 ID（12 位十六进制 JTI）": {
    "en": "Child token ID (12-char hex JTI)",
    "ja": "サブトークン ID（12桁16進 JTI）",
    "ko": "하위 토큰 ID (12자리 16진수 JTI)",
    "es": "ID de subtoken (JTI hexadecimal de 12 caracteres)",
    "fr": "ID du sous-jeton (JTI hexadécimal de 12 caractères)",
    "de": "Sub-Token-ID (12-stellige Hex-JTI)"
  },
  "存在": {
    "en": "present",
    "ja": "あり",
    "ko": "존재함",
    "es": "presente",
    "fr": "présent",
    "de": "vorhanden"
  },
  "安全提示: 当前监听非回环地址，请务必妥善保管 API Key 并做好防火墙隔离。": {
    "en": "Security notice: listening on a non-loopback address; keep your API keys safe and enforce firewall rules.",
    "ja": "セキュリティ警告: 非ループバックアドレスで待受中です。API キー管理とファイアウォール制限を徹底してください。",
    "ko": "보안 안내: 루프백이 아닌 주소에서 리스닝 중입니다. API Key 보안 및 방화벽 격리에 유의하세요.",
    "es": "Aviso de seguridad: escuchando en una dirección no loopback; protege tu API Key y configura el cortafuegos.",
    "fr": "Alerte sécurité : écoute sur une adresse non-loopback ; protégez votre clé API et isolez via pare-feu.",
    "de": "Sicherheitshinweis: Lauscht auf Nicht-Loopback-Adresse; API-Key schützen und Firewall absichern."
  },
  "安全门禁拦截：当前任务处于 `needs_approval`（154 操作确认卡片）。必须先向终端用户展示风险提示与完整命令详情并取得明确确认，然后携带 `user_confirmed: true` 与 `action_choice` 提交。": {
    "en": "Safety gate blocked: task is in `needs_approval` (154 action confirmation card). You MUST present the risk warning and full command details to the end user, obtain explicit confirmation, and call again with `user_confirmed: true` and `action_choice`.",
    "ja": "安全ゲート遮断: タスクは `needs_approval`（154 操作確認カード）状態です。先にリスク警告とコマンド詳細をユーザーへ提示して明示的な承認を得てから、`user_confirmed: true` と `action_choice` を指定して送信してください。",
    "ko": "보안 게이트 차단: 현재 작업이 `needs_approval`(154 작업 확인 카드) 상태입니다. 먼저 사용자에게 위험 경고와 전체 명령 세부 정보를 보여주고 명시적 승인을 받은 뒤 `user_confirmed: true` 및 `action_choice`와 함께 제출하세요.",
    "es": "Bloqueo de seguridad: la tarea está en `needs_approval` (tarjeta 154). Muestra primero los riesgos y comandos al usuario, obtén confirmación explícita y envía `user_confirmed: true` con `action_choice`.",
    "fr": "Garde-fou déclenché : la tâche est en `needs_approval` (carte 154). Présentez les risques et la commande complète à l'utilisateur, obtenez sa confirmation explicite, puis soumettez avec `user_confirmed: true` et `action_choice`.",
    "de": "Sicherheitsgate blockiert: Aufgabe steht auf `needs_approval` (154-Bestätigungskarte). Zeigen Sie dem Nutzer zuerst Risikohinweis und Befehlsdetails und senden Sie erst nach Zustimmung `user_confirmed: true` und `action_choice`."
  },
  "安装 Claude Code Agent 时不修改 ~/.claude.json": {
    "en": "Do not modify `~/.claude.json` when installing Claude Code agents",
    "ja": "Claude Code Agent 導入時に `~/.claude.json` を変更しない",
    "ko": "Claude Code Agent 설치 시 `~/.claude.json`을 수정하지 않음",
    "es": "No modificar `~/.claude.json` al instalar agentes de Claude Code",
    "fr": "Ne pas modifier `~/.claude.json` lors de l'installation pour Claude Code",
    "de": "`~/.claude.json` bei der Claude-Code-Agent-Installation nicht ändern"
  },
  "完整": {
    "en": "complete",
    "ja": "完全",
    "ko": "완전함",
    "es": "completo",
    "fr": "complet",
    "de": "vollständig"
  },
  "实时展开竖线思考块": {
    "en": "Live expanded thinking rail",
    "ja": "リアルタイム展開思考ブロック",
    "ko": "실시간 세로선 사고 블록 펼치기",
    "es": "Bloque de pensamiento expandido en vivo",
    "fr": "Bloc de réflexion déplié en direct",
    "de": "Ausgeklappter Live-Gedankenblock"
  },
  "实时展开竖线思考树": {
    "en": "Live expanded thinking tree",
    "ja": "リアルタイム展開思考ツリー",
    "ko": "실시간 사고 트리 펼치기",
    "es": "Árbol de pensamiento expandido en vivo",
    "fr": "Arbre de réflexion déplié en direct",
    "de": "Ausgeklappter Live-Gedankenbaum"
  },
  "实时展示模型思考过程摘要": {
    "en": "Show live model thinking summaries",
    "ja": "モデルの思考プロセス要約をリアルタイム表示",
    "ko": "모델 사고 과정 요약을 실시간으로 표시",
    "es": "Mostrar resumen del proceso de pensamiento en tiempo real",
    "fr": "Afficher le résumé de réflexion du modèle en direct",
    "de": "Gedankenzusammenfassung des Modells live anzeigen"
  },
  "实际响应模型:": {
    "en": "Actual responding model:",
    "ja": "応答モデル:",
    "ko": "실제 응답 모델:",
    "es": "Modelo de respuesta real:",
    "fr": "Modèle ayant répondu :",
    "de": "Antwortendes Modell:"
  },
  "宿主会话标识（传宿主 conversationId 即可自动维持多轮连续上下文）": {
    "en": "Host session key (pass host `conversationId` to maintain multi-turn context automatically)",
    "ja": "ホストセッション識別子（ホストの `conversationId` を渡すとマルチターン文脈を自動維持）",
    "ko": "호스트 세션 식별자 (호스트 `conversationId`를 전달하면 다중 턴 컨텍스트 자동 유지)",
    "es": "Clave de sesión anfitriona (pasa el `conversationId` para mantener contexto multiturno)",
    "fr": "Identifiant de session hôte (passez `conversationId` pour maintenir le contexte multi-tours)",
    "de": "Host-Sitzungsschlüssel (`conversationId` übergeben für automatischen Mehrrunden-Kontext)"
  },
  "宿主会话标识（建议传当前宿主 conversationId，以实现按会话独立绑定上下文与模型）": {
    "en": "Host session key (pass current host `conversationId` for per-chat isolated context & model binding)",
    "ja": "ホストセッション識別子（セッション別の文脈・モデル紐付けのため現在の `conversationId` を推奨）",
    "ko": "호스트 세션 식별자 (세션별 독립 컨텍스트 및 모델 바인딩을 위해 현재 `conversationId` 권장)",
    "es": "Clave de sesión anfitriona (se recomienda pasar `conversationId` para aislar contexto y modelo por chat)",
    "fr": "Identifiant de session hôte (recommandé : `conversationId` actif pour lier contexte et modèle par session)",
    "de": "Host-Sitzungsschlüssel (aktuelle `conversationId` empfohlen für sitzungsweise Modell- & Kontextbindung)"
  },
  "对已有任务续发下一轮消息、提交 151 选择题答案或经用户确认后响应 154 操作确认卡（154 确认卡强制要求 user_confirmed=true）。": {
    "en": "Send a follow-up message to an existing task, submit 151 questionnaire answers, or respond to a 154 action confirmation card after explicit user approval (154 cards strictly require `user_confirmed=true`).",
    "ja": "既存タスクへの続行メッセージ送信、151 選択アンケートの回答提出、またはユーザー承認後の 154 操作確認カードへの応答を行います（154 カードは `user_confirmed=true` 必須）。",
    "ko": "기존 작업에 후속 메시지 전송, 151 객관식 설문 답변 제출 또는 사용자 승인 후 154 작업 확인 카드에 응답합니다 (154 카드는 `user_confirmed=true` 필수).",
    "es": "Envía un mensaje de continuación a una tarea existente, responde un cuestionario 151 o confirma una tarjeta 154 tras aprobación explícita del usuario (`user_confirmed=true` obligatorio).",
    "fr": "Envoie un message de suivi à une tâche existante, soumet les réponses d'un questionnaire 151 ou répond à une carte 154 après accord de l'utilisateur (`user_confirmed=true` requis).",
    "de": "Sendet eine Folgenachricht an eine bestehende Aufgabe, übermittelt 151-Fragebogenantworten oder beantwortet nach Nutzerfreigabe eine 154-Bestätigungskarte (`user_confirmed=true` erforderlich)."
  },
  "导入并清洗 Cookie 到本地 cookie.txt (0600)": {
    "en": "Import and sanitize cookies into local `cookie.txt` (0600)",
    "ja": "Cookie をインポート・整形してローカル `cookie.txt` (0600) に保存",
    "ko": "Cookie를 가져와 정제한 뒤 로컬 `cookie.txt` (0600)에 저장",
    "es": "Importar y normalizar cookies en `cookie.txt` local (0600)",
    "fr": "Importer et nettoyer les cookies dans `cookie.txt` local (0600)",
    "de": "Cookies importieren, bereinigen und lokal in `cookie.txt` (0600) speichern"
  },
  "导出失败": {
    "en": "Export Failed",
    "ja": "エクスポート失敗",
    "ko": "내보내기 실패",
    "es": "Error al exportar",
    "fr": "Échec de l'exportation",
    "de": "Export fehlgeschlagen"
  },
  "导出提示": {
    "en": "Export Notice",
    "ja": "エクスポート案内",
    "ko": "내보내기 안내",
    "es": "Aviso de exportación",
    "fr": "Info d'exportation",
    "de": "Exporthinweis"
  },
  "将 agx 接入 Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY 的 `/model` 模型选择器": {
    "en": "Connect agx to `/model` pickers in Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY",
    "ja": "agx を Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY の `/model` セレクタに接続",
    "ko": "agx를 Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY의 `/model` 선택기에 연결",
    "es": "Conectar agx al selector `/model` de Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY",
    "fr": "Connecter agx au sélecteur `/model` de Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY",
    "de": "agx mit der `/model`-Auswahl in Cursor / Cherry Studio / OpenCode / Codex / Claude / AGY verbinden"
  },
  "将当前会话导出为本地 Markdown 文件（如 /export ./note.md）": {
    "en": "Export current conversation to a local Markdown file (e.g. `/export ./note.md`)",
    "ja": "現在の会話をローカル Markdown ファイルに出力（例: `/export ./note.md`）",
    "ko": "현재 세션을 로컬 Markdown 파일로 내보내기 (예: `/export ./note.md`)",
    "es": "Exportar la sesión actual a un archivo Markdown local (ej. `/export ./note.md`)",
    "fr": "Exporter la session actuelle en fichier Markdown local (ex. `/export ./note.md`)",
    "de": "Aktuelle Sitzung als lokale Markdown-Datei exportieren (z. B. `/export ./note.md`)"
  },
  "将当前模型/effort/通道保存为全局默认": {
    "en": "Save current model/effort/transport as global defaults",
    "ja": "現在のモデル・effort・チャネルをグローバル既定として保存",
    "ko": "현재 모델/effort/채널을 전역 기본값으로 저장",
    "es": "Guardar modelo/effort/canal actuales como predeterminados globales",
    "fr": "Enregistrer le modèle/effort/canal actuels par défaut",
    "de": "Aktuelles Modell/Effort/Kanal als globalen Standard speichern"
  },
  "将当前模型、effort 与通道保存为全局默认": {
    "en": "Save current model, effort, and transport as global defaults",
    "ja": "現在のモデル・effort・チャネルをグローバル既定として保存",
    "ko": "현재 모델, effort 및 채널을 전역 기본값으로 저장",
    "es": "Guardar modelo, effort y canal actuales como predeterminados globales",
    "fr": "Enregistrer le modèle, l'effort et le canal actuels par défaut",
    "de": "Aktuelles Modell, Effort und Kanal als globalen Standard speichern"
  },
  "将当前模型与 effort 保存为全局默认": {
    "en": "Save current model and effort as global defaults",
    "ja": "現在のモデルと effort をグローバル既定として保存",
    "ko": "현재 모델과 effort를 전역 기본값으로 저장",
    "es": "Guardar modelo y effort actuales como predeterminados globales",
    "fr": "Enregistrer le modèle et l'effort actuels par défaut",
    "de": "Aktuelles Modell und Effort als globalen Standard speichern"
  },
  "尚无对话记录。": {
    "en": "No conversation turns yet.",
    "ja": "まだ会話履歴がありません。",
    "ko": "아직 대화 기록이 없습니다.",
    "es": "Aún no hay historial de conversación.",
    "fr": "Aucun tour de conversation pour l'instant.",
    "de": "Noch kein Gesprächsverlauf vorhanden."
  },
  "尚无远程 HTTP MCP 审计日志。": {
    "en": "No remote HTTP MCP audit logs yet.",
    "ja": "リモート HTTP MCP 監査ログはまだありません。",
    "ko": "원격 HTTP MCP 감사 로그가 아직 없습니다.",
    "es": "Aún no hay registros de auditoría HTTP MCP.",
    "fr": "Aucun journal d'audit HTTP MCP distant.",
    "de": "Noch keine Remote-HTTP-MCP-Audit-Logs vorhanden."
  },
  "尚未初始化 Vertex 网关配置。运行 `agx gateway init` 或 `agx gateway start` 即可一键生成。": {
    "en": "Vertex gateway config is not initialized yet. Run `agx gateway init` or `agx gateway start` to generate it.",
    "ja": "Vertex ゲートウェイ設定が未初期化です。`agx gateway init` または `agx gateway start` で生成できます。",
    "ko": "Vertex 게이트웨이 설정이 아직 초기화되지 않았습니다. `agx gateway init` 또는 `agx gateway start`를 실행하세요.",
    "es": "La pasarela Vertex aún no está inicializada. Ejecuta `agx gateway init` o `agx gateway start`.",
    "fr": "La passerelle Vertex n'est pas encore initialisée. Lancez `agx gateway init` ou `agx gateway start`.",
    "de": "Vertex-Gateway-Konfiguration noch nicht initialisiert. Mit `agx gateway init` oder `agx gateway start` erzeugen."
  },
  "就绪": {
    "en": "ready",
    "ja": "準備完了",
    "ko": "준비됨",
    "es": "listo",
    "fr": "prêt",
    "de": "bereit"
  },
  "展开/收起网关状态面板 (同 Ctrl+G)": {
    "en": "Toggle gateway status panel (same as Ctrl+G)",
    "ja": "ゲートウェイ状態パネルを開閉 (Ctrl+G と同じ)",
    "ko": "게이트웨이 상태 패널 펼치기/접기 (Ctrl+G와 동일)",
    "es": "Mostrar/ocultar panel de pasarela (igual que Ctrl+G)",
    "fr": "Afficher/masquer le panneau passerelle (comme Ctrl+G)",
    "de": "Gateway-Statuspanel ein-/ausklappen (wie Ctrl+G)"
  },
  "展开思考树": {
    "en": "Expanded thoughts",
    "ja": "思考を展開",
    "ko": "사고 트리 펼침",
    "es": "Pensamiento expandido",
    "fr": "Réflexion dépliée",
    "de": "Gedanken ausgeklappt"
  },
  "已保存全局默认配置": {
    "en": "Saved Global Defaults",
    "ja": "グローバル既定設定を保存しました",
    "ko": "전역 기본 설정 저장됨",
    "es": "Configuración global guardada",
    "fr": "Configuration par défaut enregistrée",
    "de": "Globale Standardkonfiguration gespeichert"
  },
  "已允许": {
    "en": "Allowed",
    "ja": "許可済み",
    "ko": "허용됨",
    "es": "Permitido",
    "fr": "Autorisé",
    "de": "Erlaubt"
  },
  "已写入 0600 权限配置并立即生效": {
    "en": "Saved to 0600 config and applied immediately",
    "ja": "0600 権限の設定に保存し、即時反映しました",
    "ko": "0600 권한 설정에 저장되어 즉시 적용됨",
    "es": "Guardado con permisos 0600 y aplicado al instante",
    "fr": "Enregistré en 0600 et appliqué immédiatement",
    "de": "Mit Berechtigung 0600 gespeichert und sofort aktiv"
  },
  "已切换并重启": {
    "en": " switched & restarted",
    "ja": " 切替・再起動済み",
    "ko": " 전환 및 재시작됨",
    "es": " cambiada y reiniciada",
    "fr": " basculée et redémarrée",
    "de": " gewechselt & neu gestartet"
  },
  " 已切换并重启": {
    "en": " switched & restarted",
    "ja": " 切替・再起動済み",
    "ko": " 전환 및 재시작됨",
    "es": " cambiada y reiniciada",
    "fr": " basculée et redémarrée",
    "de": " gewechselt & neu gestartet"
  },
  "已初始化": {
    "en": "Initialized ",
    "ja": "初期化完了: ",
    "ko": "초기화 완료: ",
    "es": "Inicializada ",
    "fr": "Initialisée : ",
    "de": "Initialisiert: "
  },
  "已发送中断信号，保留会话上下文": {
    "en": "Interrupt signal sent; session context preserved",
    "ja": "中断シグナルを送信しました（セッション文脈は保持）",
    "ko": "중단 신호 전송됨 (세션 컨텍스트 유지)",
    "es": "Señal de interrupción enviada; contexto conservado",
    "fr": "Signal d'interruption envoyé ; contexte conservé",
    "de": "Abbruchsignal gesendet; Sitzungskontext bleibt erhalten"
  },
  "已取消剪贴板监听。": {
    "en": "Clipboard watch cancelled.",
    "ja": "クリップボード監視をキャンセルしました。",
    "ko": "클립보드 감시를 취소했습니다.",
    "es": "Escucha de portapapeles cancelada.",
    "fr": "Écoute du presse-papiers annulée.",
    "de": "Zwischenablage-Überwachung abgebrochen."
  },
  "已取消选择历史会话。": {
    "en": "Session selection cancelled.",
    "ja": "履歴セッションの選択をキャンセルしました。",
    "ko": "대화 기록 선택을 취소했습니다.",
    "es": "Selección de sesión cancelada.",
    "fr": "Sélection de session annulée.",
    "de": "Sitzungsauswahl abgebrochen."
  },
  "已吊销": {
    "en": "revoked",
    "ja": "失効済み",
    "ko": "폐기됨",
    "es": "revocada",
    "fr": "révoquée",
    "de": "widerrufen"
  },
  "已启动": {
    "en": " started",
    "ja": " 起動済み",
    "ko": " 시작됨",
    "es": " iniciada",
    "fr": " démarrée",
    "de": " gestartet"
  },
  " 已启动": {
    "en": " started",
    "ja": " 起動済み",
    "ko": " 시작됨",
    "es": " iniciada",
    "fr": " démarrée",
    "de": " gestartet"
  },
  "已回到最新底部并恢复自动跟随": {
    "en": "Jumped to bottom and resumed auto-follow",
    "ja": "最新位置へ戻り自動追従を再開しました",
    "ko": "맨 아래로 이동하여 자동 스크롤 복원됨",
    "es": "En el final de la conversación; autoseguimiento activo",
    "fr": "Retour en bas et suivi automatique réactivé",
    "de": "Zum Ende gesprungen und Auto-Follow aktiviert"
  },
  "已复制 Vertex 网关 Base URL 与 API Key 到剪贴板": {
    "en": "Copied Vertex gateway Base URL & API key to clipboard",
    "ja": "Vertex ゲートウェイの Base URL と API キーをクリップボードにコピーしました",
    "ko": "Vertex 게이트웨이 Base URL과 API Key를 클립보드에 복사했습니다",
    "es": "Base URL y clave API de Vertex copiadas al portapapeles",
    "fr": "Base URL et clé API Vertex copiées dans le presse-papiers",
    "de": "Vertex-Gateway-Base-URL & API-Key in die Zwischenablage kopiert"
  },
  "已复制到剪贴板": {
    "en": "Copied to Clipboard",
    "ja": "クリップボードにコピーしました",
    "ko": "클립보드에 복사됨",
    "es": "Copiado al portapapeles",
    "fr": "Copié dans le presse-papiers",
    "de": "In die Zwischenablage kopiert"
  },
  "已安装": {
    "en": "installed",
    "ja": "導入済み",
    "ko": "설치됨",
    "es": "instalado",
    "fr": "installé",
    "de": "installiert"
  },
  "已安装但已禁用 (运行 `agy plugin enable agx-relay` 启用)": {
    "en": "installed but disabled (run `agy plugin enable agx-relay` to enable)",
    "ja": "導入済み・無効（`agy plugin enable agx-relay` で有効化）",
    "ko": "설치되었으나 비활성화됨 (`agy plugin enable agx-relay`로 활성화)",
    "es": "instalado pero deshabilitado (ejecuta `agy plugin enable agx-relay`)",
    "fr": "installé mais désactivé (exécutez `agy plugin enable agx-relay`)",
    "de": "installiert, aber deaktiviert (`agy plugin enable agx-relay` zum Aktivieren)"
  },
  "已安装并启用": {
    "en": "installed & enabled",
    "ja": "導入・有効化済み",
    "ko": "설치 및 활성화됨",
    "es": "instalado y activo",
    "fr": "installé et activé",
    "de": "installiert & aktiviert"
  },
  "已实时生效（无需重启运行中的网关）": {
    "en": "Applied immediately (no gateway restart required)",
    "ja": "即時反映されました（稼働中のゲートウェイ再起動は不要）",
    "ko": "즉시 반영되었습니다 (실행 중인 게이트웨이 재시작 불필요)",
    "es": "Aplicado en caliente (sin reiniciar la pasarela activa)",
    "fr": "Appliqué immédiatement (sans redémarrer la passerelle)",
    "de": "Sofort aktiv (kein Neustart des laufenden Gateways nötig)"
  },
  "已开启全新会话": {
    "en": "Started New Session",
    "ja": "新規セッションを開始しました",
    "ko": "새 세션 시작됨",
    "es": "Nueva sesión iniciada",
    "fr": "Nouvelle session démarrée",
    "de": "Neue Sitzung gestartet"
  },
  "已开启全新会话（保留当前模型、effort 与 thinking 设置）": {
    "en": "Started a new session (kept current model, effort, and thinking settings)",
    "ja": "新規セッションを開始しました（現在のモデル・effort・thinking 設定を維持）",
    "ko": "새 세션을 시작했습니다 (현재 모델, effort 및 thinking 설정 유지)",
    "es": "Nueva sesión iniciada (manteniendo modelo, effort y thinking actuales)",
    "fr": "Nouvelle session démarrée (modèle, effort et thinking conservés)",
    "de": "Neue Sitzung gestartet (Modell-, Effort- und Thinking-Einstellungen beibehalten)"
  },
  "已开启鼠标滚轮直接捕获（此时拖选复制需按住 Option 键）": {
    "en": "Mouse wheel capture enabled (hold Option/Alt to drag-select text)",
    "ja": "マウスホイール直接捕捉を有効化しました（ドラッグ選択コピーは Option キー併用）",
    "ko": "마우스 휠 직접 캡처 켜짐 (드래그 복사 시 Option 키를 누르세요)",
    "es": "Captura de rueda de ratón activada (mantén Option/Alt para seleccionar texto)",
    "fr": "Capture molette activée (maintenez Option/Alt pour sélectionner du texte)",
    "de": "Mausrad-Erfassung aktiviert (Option/Alt gedrückt halten zum Textmarkieren)"
  },
  "已恢复自由划选复制模式（鼠标可直接拖选代码，触控板通过 1007 协议滚动历史）": {
    "en": "Free drag-to-copy restored (drag mouse to copy code; trackpad scrolls via DECSET 1007)",
    "ja": "自由ドラッグ選択モードに戻しました（マウスで直接コピー可、トラックパッドは 1007 プロトコルでスクロール）",
    "ko": "자유 드래그 복사 모드 복원됨 (마우스 드래그로 코드 복사, 트랙패드는 1007 프로토콜로 스크롤)",
    "es": "Modo de selección libre restaurado (arrastra para copiar; scroll con trackpad vía 1007)",
    "fr": "Sélection souris libre rétablie (glissez pour copier ; défilement pavé tactile via 1007)",
    "de": "Freies Maus-Markieren aktiv (Code per Maus ziehen kopieren; Trackpad scrollt via DECSET 1007)"
  },
  "已扫描所有候选 Chrome Profile，但均未处于有效的 Gemini 登录状态。": {
    "en": "Scanned all candidate Chrome profiles, but none had an active Gemini login session.",
    "ja": "すべての候補ブラウザプロファイルを走査しましたが、有効な Gemini ログイン状態が見つかりませんでした。",
    "ko": "모든 후보 브라우저 프로필을 스캔했으나 유효한 Gemini 로그인 세션이 없습니다.",
    "es": "Se escanearon todos los perfiles del navegador, pero ninguno tiene sesión activa en Gemini.",
    "fr": "Tous les profils navigateur candidats ont été analysés sans session Gemini active.",
    "de": "Alle Browser-Profile wurden geprüft, aber keines enthält eine aktive Gemini-Anmeldung."
  },
  "已拒绝": {
    "en": "Denied",
    "ja": "拒否済み",
    "ko": "거부됨",
    "es": "Denegado",
    "fr": "Refusé",
    "de": "Abgelehnt"
  },
  "已提交选择，正在继续对话…": {
    "en": "Selection submitted; continuing conversation…",
    "ja": "選択を送信しました。会話を続行しています…",
    "ko": "선택 항목을 제출했습니다. 대화를 이어갑니다…",
    "es": "Selección enviada; continuando conversación…",
    "fr": "Choix envoyé ; reprise de la conversation…",
    "de": "Auswahl gesendet; Gespräch wird fortgesetzt…"
  },
  "已支持": {
    "en": "supported",
    "ja": "対応",
    "ko": "지원됨",
    "es": "compatible",
    "fr": "pris en charge",
    "de": "unterstützt"
  },
  "已收起选择面板（按 Ctrl+P 或 /resume 可重新打开）": {
    "en": "Picker dismissed (press Ctrl+P or /resume to reopen)",
    "ja": "選択パネルを閉じました（Ctrl+P または /resume で再表示）",
    "ko": "선택 패널 닫힘 (Ctrl+P 또는 /resume으로 다시 열기)",
    "es": "Panel cerrado (pulsa Ctrl+P o /resume para reabrir)",
    "fr": "Panneau fermé (Ctrl+P ou /resume pour rouvrir)",
    "de": "Auswahlpanel geschlossen (Ctrl+P oder /resume zum Öffnen)"
  },
  "已更新": {
    "en": "Updated ",
    "ja": "更新完了: ",
    "ko": "업데이트 완료: ",
    "es": "Actualizada ",
    "fr": "Mise à jour : ",
    "de": "Aktualisiert: "
  },
  "已更新默认配置:": {
    "en": "Updated default configuration:",
    "ja": "既定設定を更新しました:",
    "ko": "기본 설정 업데이트됨:",
    "es": "Configuración predeterminada actualizada:",
    "fr": "Configuration par défaut mise à jour :",
    "de": "Standardkonfiguration aktualisiert:"
  },
  "已清空会话过滤词（再按 Esc 关闭选择面板）": {
    "en": "Cleared search filter (press Esc again to close picker)",
    "ja": "検索フィルタをクリアしました（もう一度 Esc で閉じます）",
    "ko": "검색 필터 지움 (Esc를 다시 누르면 패널 닫기)",
    "es": "Filtro borrado (pulsa Esc otra vez para cerrar)",
    "fr": "Filtre effacé (appuyez encore sur Échap pour fermer)",
    "de": "Suchfilter geleert (erneut Esc drücken zum Schließen)"
  },
  "已清空视口（当前会话上下文保持不变）": {
    "en": "Viewport cleared (current conversation context preserved)",
    "ja": "画面表示をクリアしました（現在の会話文脈は維持）",
    "ko": "화면이 정리되었습니다 (현재 대화 컨텍스트는 유지됨)",
    "es": "Vista limpiada (el contexto de la conversación se mantiene)",
    "fr": "Affichage effacé (contexte de conversation conservé)",
    "de": "Ansicht geleert (aktueller Gesprächskontext bleibt erhalten)"
  },
  "已清空输入（再次按 Ctrl+C 或输入 /exit 退出）": {
    "en": "Input cleared (press Ctrl+C again or type /exit to quit)",
    "ja": "入力をクリアしました（もう一度 Ctrl+C または /exit で終了）",
    "ko": "입력을 지웠습니다 (Ctrl+C를 다시 누르거나 /exit로 종료)",
    "es": "Entrada borrada (pulsa Ctrl+C de nuevo o /exit para salir)",
    "fr": "Saisie effacée (Ctrl+C à nouveau ou /exit pour quitter)",
    "de": "Eingabe geleert (erneut Ctrl+C oder /exit zum Beenden)"
  },
  "已清空输入（空输入再按两次 Ctrl+C 或输入 /exit 退出）": {
    "en": "Input cleared (press Ctrl+C twice on empty input or type /exit to quit)",
    "ja": "入力をクリアしました（空欄で Ctrl+C を2回押すか /exit で終了）",
    "ko": "입력을 지웠습니다 (빈 입력에서 Ctrl+C 두 번 또는 /exit로 종료)",
    "es": "Entrada borrada (pulsa Ctrl+C dos veces en vacío o /exit para salir)",
    "fr": "Saisie effacée (Ctrl+C deux fois à vide ou /exit pour quitter)",
    "de": "Eingabe geleert (bei leerem Feld zweimal Ctrl+C oder /exit zum Beenden)"
  },
  "已滚动至当前历史记录顶部（按 End 或 /bottom 回到最新底部）": {
    "en": "Scrolled to top of loaded history (press End or /bottom to return to bottom)",
    "ja": "履歴の先頭へ移動しました（End または /bottom で最新位置へ戻る）",
    "ko": "불러온 기록 맨 위로 이동함 (End 또는 /bottom으로 맨 아래 복귀)",
    "es": "Al inicio del historial cargado (pulsa End o /bottom para volver abajo)",
    "fr": "Haut de l'historique atteint (Fin ou /bottom pour revenir en bas)",
    "de": "Zum Anfang des Verlaufs gescrollt (End oder /bottom für das Ende)"
  },
  "已登录": {
    "en": "logged in",
    "ja": "ログイン済み",
    "ko": "로그인됨",
    "es": "conectado",
    "fr": "connecté",
    "de": "angemeldet"
  },
  "已签发限时受控 MCP 接入令牌（发给云端使用，到期自动失效）": {
    "en": "Issued time-limited scoped MCP access token (auto-expires at TTL)",
    "ja": "期限付き制限 MCP アクセストークンを発行しました（期限到来で自動失効）",
    "ko": "시간 제한 제어형 MCP 접속 토큰 발급 완료 (만료 시 자동 무효화)",
    "es": "Token MCP temporal emitido (caduca automáticamente al vencer el TTL)",
    "fr": "Jeton d'accès MCP temporaire émis (expire automatiquement)",
    "de": "Zeitlich begrenztes MCP-Zugriffstoken ausgestellt (läuft automatisch ab)"
  },
  "已自动生成新的 Vertex AI API Key 并以 0600 权限写入本地配置。": {
    "en": "Generated a new Vertex AI API Key and saved it to local config (mode 0600).",
    "ja": "新しい Vertex AI API キーを自動生成し、0600 権限でローカル設定に保存しました。",
    "ko": "새 Vertex AI API Key를 자동 생성하여 0600 권한으로 로컬 설정에 저장했습니다.",
    "es": "Nueva clave API de Vertex AI generada y guardada en la configuración local (permisos 0600).",
    "fr": "Nouvelle clé API Vertex AI générée et enregistrée localement (permissions 0600).",
    "de": "Neuer Vertex-AI-API-Key erzeugt und mit Berechtigung 0600 lokal gespeichert."
  },
  "已退出 agx 交互模式。": {
    "en": "Exited agx interactive mode.",
    "ja": "agx 対話モードを終了しました。",
    "ko": "agx 대화형 모드를 종료했습니다.",
    "es": "Has salido del modo interactivo de agx.",
    "fr": "Mode interactif agx quitté.",
    "de": "Interaktiven agx-Modus beendet."
  },
  "已退出自定义输入，返回选项列表": {
    "en": "Exited custom input; returned to option list",
    "ja": "自由入力を終了し選択肢一覧に戻りました",
    "ko": "직접 입력을 종료하고 옵션 목록으로 돌아왔습니다",
    "es": "Saliste de la entrada personalizada; volviendo a opciones",
    "fr": "Saisie libre quittée ; retour aux options",
    "de": "Eigene Eingabe verlassen; zurück zur Optionsliste"
  },
  "已重置为内置默认配置:": {
    "en": "Reset to built-in defaults:",
    "ja": "内蔵の既定設定にリセットしました:",
    "ko": "내장 기본 설정으로 초기화됨:",
    "es": "Restablecido a los valores predeterminados:",
    "fr": "Réinitialisé aux valeurs par défaut :",
    "de": "Auf Standardwerte zurückgesetzt:"
  },
  "常用修改示例:": {
    "en": "Common configuration examples:",
    "ja": "よく使う設定変更例:",
    "ko": "자주 쓰는 설정 변경 예시:",
    "es": "Ejemplos comunes de configuración:",
    "fr": "Exemples courants de configuration :",
    "de": "Häufige Konfigurationsbeispiele:"
  },
  "常规续聊文本": {
    "en": "Follow-up message text",
    "ja": "通常の続行メッセージ",
    "ko": "일반 후속 대화 텍스트",
    "es": "Texto de continuación",
    "fr": "Message de suivi",
    "de": "Folgenachrichtentext"
  },
  "开关鼠标滚轮直接捕获（默认关闭以支持鼠标左键直接划选复制，触控板通过 1007 协议原生可滚）": {
    "en": "Toggle direct mouse wheel capture (off by default so left-drag copies text cleanly while trackpad scrolls natively via 1007)",
    "ja": "マウスホイール直接捕捉を切替（標準オフで左ドラッグ選択コピー可能、トラックパッドは 1007 でネイティブスクロール）",
    "ko": "마우스 휠 직접 캡처 토글 (기본 꺼짐으로 마우스 좌클릭 드래그 복사 지원, 트랙패드는 1007 프로토콜로 스크롤)",
    "es": "Alternar captura directa de rueda de ratón (apagada por defecto para seleccionar con ratón y desplazar con trackpad vía 1007)",
    "fr": "Basculer la capture molette souris (désactivée par défaut pour copier à la souris tout en défilant au pavé tactile via 1007)",
    "de": "Direkte Mausrad-Erfassung umschalten (standardmäßig aus für Maus-Textauswahl bei nativem Trackpad-Scrollen via 1007)"
  },
  "开启": {
    "en": "enabled",
    "ja": "オン",
    "ko": "켜짐",
    "es": "activado",
    "fr": "activé",
    "de": "aktiviert"
  },
  "开启全新会话（保留当前模型与参数）": {
    "en": "Start a new session (keep current model & settings)",
    "ja": "新規セッションを開始（現在のモデルと設定を維持）",
    "ko": "새 세션 시작 (현재 모델 및 설정 유지)",
    "es": "Iniciar nueva sesión (conservando modelo y parámetros)",
    "fr": "Démarrer une nouvelle session (modèle et paramètres conservés)",
    "de": "Neue Sitzung starten (Modell & Parameter beibehalten)"
  },
  "开启全新会话（保留模型、effort 与网关状态）": {
    "en": "Start a new session (keep model, effort, and gateway state)",
    "ja": "新規セッションを開始（モデル・effort・ゲートウェイ状態を維持）",
    "ko": "새 세션 시작 (모델, effort 및 게이트웨이 상태 유지)",
    "es": "Iniciar nueva sesión (conservando modelo, effort y pasarela)",
    "fr": "Démarrer une nouvelle session (modèle, effort et passerelle conservés)",
    "de": "Neue Sitzung starten (Modell, Effort und Gateway-Status behalten)"
  },
  "弹出 Gemini 网页历史会话列表，交互选择并直接续聊（也可直接传关键字/ID/分享链接）": {
    "en": "Open interactive Gemini Web conversation picker to resume (or pass keyword / ID / share URL directly)",
    "ja": "Gemini Web 履歴一覧を開いて対話選択・再開（キーワード / ID / 共有リンクの直接指定も可）",
    "ko": "Gemini 웹 대화 기록 선택기를 열어 바로 이어하기 (키워드/ID/공유 링크 직접 전달 가능)",
    "es": "Abrir selector interactivo de historial Gemini Web para continuar (o pasar filtro / ID / enlace)",
    "fr": "Ouvrir le sélecteur interactif d'historique Gemini Web pour reprendre (ou passer mot-clé / ID / lien)",
    "de": "Interaktive Gemini-Web-Verlaufsauswahl zum Fortsetzen öffnen (oder Suchwort / ID / Share-Link übergeben)"
  },
  "弹出 Gemini 网页历史会话选择面板（或传关键字/ID/分享链接）": {
    "en": "Open Gemini Web conversation picker panel (or pass keyword / ID / share link)",
    "ja": "Gemini Web 履歴セッション選択パネルを開く（キーワード / ID / 共有リンク指定可）",
    "ko": "Gemini 웹 대화 기록 선택 패널 열기 (또는 키워드/ID/공유 링크 전달)",
    "es": "Abrir panel selector de historial Gemini Web (o pasar filtro / ID / enlace)",
    "fr": "Ouvrir le panneau d'historique Gemini Web (ou passer mot-clé / ID / lien)",
    "de": "Gemini-Web-Sitzungsauswahl öffnen (oder Suchwort / ID / Share-Link angeben)"
  },
  "强制从本机 Chrome/Chromium 浏览器自动提取登录态（macOS/Linux 默认优先）": {
    "en": "Force auto-extraction of login session from local Chrome/Chromium browsers (default on macOS/Linux)",
    "ja": "ローカル Chrome/Chromium 系ブラウザからの自動セッション抽出を強制（macOS/Linux の既定）",
    "ko": "로컬 Chrome/Chromium 브라우저에서 로그인 세션 자동 추출 강제 (macOS/Linux 기본 우선)",
    "es": "Forzar extracción automática de sesión desde Chrome/Chromium local (por defecto en macOS/Linux)",
    "fr": "Forcer l'extraction auto de session depuis Chrome/Chromium local (défaut sur macOS/Linux)",
    "de": "Automatische Sitzungsextraktion aus lokalem Chrome/Chromium erzwingen (Standard unter macOS/Linux)"
  },
  "强制去 Markdown 符号": {
    "en": "Strip Markdown syntax",
    "ja": "Markdown 記号を強制除去",
    "ko": "Markdown 기호 강제 제거",
    "es": "Eliminar marcas Markdown",
    "fr": "Supprimer la syntaxe Markdown",
    "de": "Markdown-Syntax entfernen"
  },
  "强制生成并替换新的主 API Key": {
    "en": "Force generate and replace primary API key",
    "ja": "新しいメイン API キーを強制再生成して置換",
    "ko": "새 기본 API Key 강제 생성 및 교체",
    "es": "Forzar generación y reemplazo de la clave API principal",
    "fr": "Forcer la génération et le remplacement de la clé API principale",
    "de": "Neuen primären API-Key erzwingen und ersetzen"
  },
  "强度 ·": {
    "en": " effort ·",
    "ja": " 強度 ·",
    "ko": " 강도 ·",
    "es": " nivel ·",
    "fr": " effort ·",
    "de": " Stufe ·"
  },
  " 强度 · ": {
    "en": " effort · ",
    "ja": " 強度 · ",
    "ko": " 강도 · ",
    "es": " nivel · ",
    "fr": " effort · ",
    "de": " Stufe · "
  },
  "当前 Google Cookie 已被服务端轮换失效（MaZiqc 未返回会话）。": {
    "en": "Current Google cookies have expired or been rotated by the server (MaZiqc returned no sessions)."
  },
  "当前 Google 登录 Cookie 已过期失效，MaZiqc 未返回会话。": {
    "en": "Current Google login cookies have expired (MaZiqc returned no sessions)."
  },
  "当前 TUI 内置网关未运行（若为后台守护进程请用 `agx gateway stop`）。": {
    "en": "Built-in TUI gateway is not running (use `agx gateway stop` if running as an external daemon).",
    "ja": "TUI 内蔵ゲートウェイは稼働していません（外部デーモンの場合は `agx gateway stop` を実行）。",
    "ko": "현재 TUI 내장 게이트웨이가 실행 중이 아닙니다 (백그라운드 데몬인 경우 `agx gateway stop` 사용).",
    "es": "La pasarela integrada en TUI no está activa (si es un demonio externo usa `agx gateway stop`).",
    "fr": "La passerelle intégrée au TUI n'est pas active (utilisez `agx gateway stop` pour un démon externe).",
    "de": "Integriertes TUI-Gateway läuft nicht (für externe Daemons `agx gateway stop` verwenden)."
  },
  "当前 TUI 综合状态": {
    "en": "Current TUI Status",
    "ja": "現在の TUI 総合ステータス",
    "ko": "현재 TUI 종합 상태",
    "es": "Estado general de la TUI",
    "fr": "État général du TUI",
    "de": "Aktueller TUI-Gesamtstatus"
  },
  "当前 Vertex AI 网关 API Key": {
    "en": "Current Vertex AI Gateway API Key",
    "ja": "現在の Vertex AI ゲートウェイ API キー",
    "ko": "현재 Vertex AI 게이트웨이 API Key",
    "es": "Clave API actual de pasarela Vertex AI",
    "fr": "Clé API actuelle de la passerelle Vertex AI",
    "de": "Aktueller Vertex-AI-Gateway-API-Key"
  },
  "当前 Vertex API Key:": {
    "en": "Current Vertex API Key:",
    "ja": "現在の Vertex API キー:",
    "ko": "현재 Vertex API Key:",
    "es": "Clave API Vertex actual:",
    "fr": "Clé API Vertex actuelle :",
    "de": "Aktueller Vertex-API-Key:"
  },
  "当前交互会话状态": {
    "en": "Current Interactive Session Status",
    "ja": "現在の対話セッション状態",
    "ko": "현재 대화형 세션 상태",
    "es": "Estado de la sesión interactiva",
    "fr": "État de la session interactive",
    "de": "Aktueller Sitzungsstatus"
  },
  "当前任务末轮没有待回答的 151 选择题问卷。": {
    "en": "Current task has no pending 151 questionnaire on its latest turn."
  },
  "当前任务末轮没有推荐追问选项。": {
    "en": "Current task has no suggested follow-up options on its latest turn."
  },
  "当前尚无可复制的助手回复。": {
    "en": "No assistant reply available to copy yet.",
    "ja": "コピー可能なアシスタント回答がまだありません。",
    "ko": "아직 복사할 어시스턴트 응답이 없습니다.",
    "es": "Aún no hay respuesta del asistente para copiar.",
    "fr": "Aucune réponse de l'assistant à copier.",
    "de": "Noch keine Assistentenantwort zum Kopieren vorhanden."
  },
  "当前尚无可导出的会话轮次。": {
    "en": "No conversation turns to export yet.",
    "ja": "エクスポート可能な会話ターンがまだありません。",
    "ko": "아직 내보낼 대화 턴이 없습니다.",
    "es": "Aún no hay turnos para exportar.",
    "fr": "Aucun tour de conversation à exporter.",
    "de": "Noch keine Gesprächsrunden zum Exportieren vorhanden."
  },
  "当前尚未接续任何历史会话，请先用 /resume 选择历史对话。": {
    "en": "No resumed conversation active; use `/resume` to pick a historical conversation first.",
    "ja": "再開中の履歴セッションがありません。先に `/resume` で履歴会話を選択してください。",
    "ko": "현재 이어가는 이전 대화가 없습니다. 먼저 `/resume`으로 대화를 선택하세요.",
    "es": "No hay ninguna sesión histórica activa; usa `/resume` primero.",
    "fr": "Aucune session historique active ; utilisez d'abord `/resume`.",
    "de": "Keine historische Sitzung aktiv; wählen Sie zuerst eine mit `/resume`."
  },
  "当前操作系统不支持浏览器数据库扫描。": {
    "en": "Browser cookie database scanning is not supported on this operating system."
  },
  "当前未登录 Gemini Agent，请先在终端运行 `agx login` 连接本机 Chrome 或导入 Cookie。": {
    "en": "Not logged in to Gemini Agent. Run `agx login` in your terminal to connect local Chrome or import cookies.",
    "ja": "Gemini Agent に未ログインです。ターミナルで `agx login` を実行して Chrome 接続または Cookie 導入を行ってください。",
    "ko": "Gemini Agent에 로그인되어 있지 않습니다. 터미널에서 `agx login`을 실행해 로컬 Chrome을 연결하거나 Cookie를 가져오세요.",
    "es": "No has iniciado sesión en Gemini Agent. Ejecuta `agx login` en tu terminal para conectar Chrome o importar cookies.",
    "fr": "Non connecté à Gemini Agent. Exécutez `agx login` dans le terminal pour connecter Chrome ou importer des cookies.",
    "de": "Nicht bei Gemini Agent angemeldet. Führen Sie im Terminal `agx login` aus, um Chrome zu verbinden oder Cookies zu importieren."
  },
  "当前未登录 Gemini Agent，请先在终端运行 `agx login`。": {
    "en": "Not logged in to Gemini Agent. Run `agx login` in your terminal first.",
    "ja": "Gemini Agent に未ログインです。先にターミナルで `agx login` を実行してください。",
    "ko": "Gemini Agent에 로그인되어 있지 않습니다. 먼저 터미널에서 `agx login`을 실행하세요.",
    "es": "No has iniciado sesión en Gemini Agent. Ejecuta `agx login` primero.",
    "fr": "Non connecté à Gemini Agent. Exécutez d'abord `agx login`.",
    "de": "Nicht bei Gemini Agent angemeldet. Bitte zuerst `agx login` ausführen."
  },
  "当前未登录或 Cookie 已过期，请先在终端运行 `agx login` 连接本机 Chrome。": {
    "en": "Not logged in or cookies expired. Run `agx login` in your terminal to reconnect local Chrome.",
    "ja": "未ログインまたは Cookie の期限切れです。ターミナルで `agx login` を実行して Chrome に接続してください。",
    "ko": "로그인되지 않았거나 Cookie가 만료되었습니다. 터미널에서 `agx login`을 실행해 로컬 Chrome을 연결하세요.",
    "es": "Sin sesión o cookies caducadas. Ejecuta `agx login` en la terminal para conectar Chrome.",
    "fr": "Non connecté ou cookies expirés. Exécutez `agx login` dans le terminal pour connecter Chrome.",
    "de": "Nicht angemeldet oder Cookies abgelaufen. Bitte `agx login` im Terminal ausführen."
  },
  "当前未获取到账号实时模型列表，可运行 `agx sync` 刷新。": {
    "en": "No live model list cached for this account yet; run `agx sync` to refresh.",
    "ja": "アカウントの利用可能モデル一覧が未取得です。`agx sync` で更新できます。",
    "ko": "현재 계정의 실시간 모델 목록이 없습니다. `agx sync`를 실행해 새로고침하세요.",
    "es": "Aún no se obtuvo la lista de modelos de la cuenta; ejecuta `agx sync`.",
    "fr": "Liste des modèles du compte non disponible ; exécutez `agx sync` pour actualiser.",
    "de": "Noch keine Live-Modellliste geladen; mit `agx sync` aktualisieren."
  },
  "当前模型:": {
    "en": "Current model:",
    "ja": "現在のモデル:",
    "ko": "현재 모델:",
    "es": "Modelo actual:",
    "fr": "Modèle actuel :",
    "de": "Aktuelles Modell:"
  },
  "当前没有正在运行的后台 HTTP MCP 守护进程。": {
    "en": "No background HTTP MCP gateway daemon is currently running.",
    "ja": "稼働中のバックグラウンド HTTP MCP デーモンはありません。",
    "ko": "현재 실행 중인 백그라운드 HTTP MCP 데몬이 없습니다.",
    "es": "No hay ningún demonio HTTP MCP ejecutándose en segundo plano.",
    "fr": "Aucun démon HTTP MCP d'arrière-plan n'est en cours d'exécution.",
    "de": "Aktuell läuft kein Hintergrund-HTTP-MCP-Daemon."
  },
  "当前状态为未登录。请先运行 `agx login` 自动连接本机 Chrome（或从剪贴板导入），或传入 --allow-unauth 仅做协议层探活。": {
    "en": "Not logged in. Run `agx login` to connect local Chrome (or import from clipboard), or pass `--allow-unauth` for protocol probing.",
    "ja": "未ログイン状態です。`agx login` でローカル Chrome に接続（またはクリップボードから導入）するか、`--allow-unauth` を指定してください。",
    "ko": "로그인되지 않은 상태입니다. `agx login`으로 로컬 Chrome을 연결(또는 클립보드 가져오기)하거나 프로토콜 점검용 `--allow-unauth`를 전달하세요.",
    "es": "No has iniciado sesión. Ejecuta `agx login` para conectar Chrome local o usa `--allow-unauth` para sondeo de protocolo.",
    "fr": "Non connecté. Exécutez `agx login` pour connecter Chrome local ou passez `--allow-unauth` pour un test protocole.",
    "de": "Nicht angemeldet. Führen Sie `agx login` aus, um Chrome zu verbinden, oder übergeben Sie `--allow-unauth` zum Protokolltest."
  },
  "当前状态为未登录。请运行 `agx login` 自动扫描本机 Chrome 登录态（或复制浏览器 cURL 导入），或传入 --allow-unauth 仅做协议层探活。": {
    "en": "Not logged in. Run `agx login` to auto-scan local Chrome (or paste browser cURL), or pass `--allow-unauth` for protocol probing.",
    "ja": "未ログイン状態です。`agx login` でローカル Chrome を自動スキャン（または cURL を導入）するか、`--allow-unauth` を指定してください。",
    "ko": "로그인되지 않은 상태입니다. `agx login`으로 로컬 Chrome 세션을 자동 스캔(또는 브라우저 cURL 가져오기)하거나 `--allow-unauth`를 사용하세요.",
    "es": "No has iniciado sesión. Ejecuta `agx login` para escanear Chrome local (o importar cURL), o pasa `--allow-unauth`.",
    "fr": "Non connecté. Lancez `agx login` pour scanner Chrome local (ou importer un cURL), ou utilisez `--allow-unauth`.",
    "de": "Nicht angemeldet. Starten Sie `agx login` zum automatischen Chrome-Scan (oder cURL-Import) bzw. mit `--allow-unauth`."
  },
  "当前状态为未登录，请先执行 `agx login` 或加 --allow-unauth 探活。": {
    "en": "Not logged in; run `agx login` first or pass `--allow-unauth` to probe.",
    "ja": "未ログインです。先に `agx login` を実行するか `--allow-unauth` を指定してください。",
    "ko": "로그인되어 있지 않습니다. 먼저 `agx login`을 실행하거나 `--allow-unauth`를 추가하세요.",
    "es": "Sin sesión iniciada; ejecuta `agx login` o añade `--allow-unauth`.",
    "fr": "Non connecté ; exécutez `agx login` ou ajoutez `--allow-unauth`.",
    "de": "Nicht angemeldet; zuerst `agx login` ausführen oder `--allow-unauth` angeben."
  },
  "当前登录 Cookie 已过期失效，请先在终端运行一次 `agx login` 自动连接本机 Chrome。": {
    "en": "Login cookies have expired. Run `agx login` once in your terminal to reconnect local Chrome.",
    "ja": "ログイン Cookie の有効期限が切れています。ターミナルで一度 `agx login` を実行してローカル Chrome に接続してください。",
    "ko": "로그인 Cookie가 만료되었습니다. 터미널에서 `agx login`을 한 번 실행해 로컬 Chrome을 자동 연결하세요.",
    "es": "Las cookies de sesión han caducado. Ejecuta `agx login` en la terminal para reconectar Chrome.",
    "fr": "Les cookies de session ont expiré. Exécutez `agx login` dans le terminal pour reconnecter Chrome.",
    "de": "Anmelde-Cookies sind abgelaufen. Bitte einmal `agx login` im Terminal ausführen, um Chrome zu verbinden."
  },
  "当前登录 Cookie 已过期失效，请在宿主机终端运行一次 `agx login` 连接本机 Chrome。": {
    "en": "Login cookies have expired. Run `agx login` once in the host terminal to reconnect local Chrome.",
    "ja": "ログイン Cookie が期限切れです。ホストのターミナルで一度 `agx login` を実行して Chrome に接続してください。",
    "ko": "로그인 Cookie가 만료되었습니다. 호스트 터미널에서 `agx login`을 실행해 로컬 Chrome을 연결하세요.",
    "es": "Las cookies de sesión han caducado. Ejecuta `agx login` en la terminal del host para conectar Chrome.",
    "fr": "Cookies expirés. Exécutez `agx login` dans le terminal hôte pour reconnecter Chrome.",
    "de": "Anmelde-Cookies abgelaufen. Bitte im Host-Terminal `agx login` ausführen, um Chrome zu verbinden."
  },
  "当前账号实时灰度位 (TSDtV.flags)": {
    "en": "Account Live Feature Flags (TSDtV.flags)",
    "ja": "アカウントのリアルタイム機能フラグ (TSDtV.flags)",
    "ko": "현재 계정 실시간 기능 플래그 (TSDtV.flags)",
    "es": "Flags de funciones en vivo de la cuenta (TSDtV.flags)",
    "fr": "Drapeaux de fonctionnalités en direct du compte (TSDtV.flags)",
    "de": "Aktive Feature-Flags des Kontos (TSDtV.flags)"
  },
  "当前轮次没有可选择的交互卡片或推荐追问。": {
    "en": "No interactive cards or follow-up suggestions on the latest turn.",
    "ja": "現在のターンには選択可能な対話カードや推奨質問がありません。",
    "ko": "현재 턴에는 선택 가능한 대화형 카드나 추천 질문이 없습니다.",
    "es": "No hay tarjetas interactivas ni sugerencias en el turno actual.",
    "fr": "Aucune carte interactive ou suggestion disponible pour ce tour.",
    "de": "Keine interaktiven Karten oder Folgeoptionen in der aktuellen Runde."
  },
  "当前轮次没有可选择的交互卡片或推荐选项": {
    "en": "No interactive cards or suggested options on the latest turn",
    "ja": "現在のターンに選択可能なカードや候補がありません",
    "ko": "현재 턴에 선택 가능한 카드나 추천 옵션이 없습니다",
    "es": "No hay tarjetas interactivas ni opciones en el turno actual",
    "fr": "Aucune carte interactive ou option disponible pour ce tour",
    "de": "Keine interaktiven Karten oder Optionen in dieser Runde"
  },
  "当前轮次没有可选择的交互卡片或推荐选项。": {
    "en": "No interactive cards or suggested options on the latest turn.",
    "ja": "現在のターンに選択可能なカードや候補がありません。",
    "ko": "현재 턴에 선택 가능한 카드나 추천 옵션이 없습니다.",
    "es": "No hay tarjetas interactivas ni opciones en el turno actual.",
    "fr": "Aucune carte interactive ou option disponible pour ce tour.",
    "de": "Keine interaktiven Karten oder Optionen in dieser Runde."
  },
  "当前还没有可复制的助手回复": {
    "en": "No assistant reply to copy yet",
    "ja": "コピー可能な回答がまだありません",
    "ko": "아직 복사할 어시스턴트 응답이 없습니다",
    "es": "Aún no hay respuesta para copiar",
    "fr": "Aucune réponse à copier pour l'instant",
    "de": "Noch keine Antwort zum Kopieren vorhanden"
  },
  "当前还没有可导出的对话内容。": {
    "en": "No conversation content to export yet.",
    "ja": "エクスポート可能な会話内容がまだありません。",
    "ko": "아직 내보낼 대화 내용이 없습니다.",
    "es": "Aún no hay conversación para exportar.",
    "fr": "Aucun contenu de conversation à exporter.",
    "de": "Noch kein Gesprächsinhalt zum Exportieren vorhanden."
  },
  "当前默认对话配置 (可用 `agx use` 修改)": {
    "en": "Current Default Chat Configuration (modify with `agx use`)",
    "ja": "現在の既定チャット設定（`agx use` で変更可能）",
    "ko": "현재 기본 대화 설정 (`agx use`로 변경 가능)",
    "es": "Configuración predeterminada de chat (modificable con `agx use`)",
    "fr": "Configuration de chat par défaut (modifiable via `agx use`)",
    "de": "Aktuelle Standard-Chatkonfiguration (änderbar mit `agx use`)"
  },
  "当前默认配置 (用 `agx use ...` 修改)": {
    "en": "Current Default Configuration (modify with `agx use ...`)",
    "ja": "現在の既定設定（`agx use ...` で変更）",
    "ko": "현재 기본 설정 (`agx use ...`로 변경)",
    "es": "Configuración predeterminada actual (cambiar con `agx use ...`)",
    "fr": "Configuration par défaut actuelle (modifier avec `agx use ...`)",
    "de": "Aktuelle Standardkonfiguration (mit `agx use ...` ändern)"
  },
  "当前默认配置:": {
    "en": "Current defaults:",
    "ja": "現在の既定設定:",
    "ko": "현재 기본 설정:",
    "es": "Valores predeterminados actuales:",
    "fr": "Configuration par défaut actuelle :",
    "de": "Aktuelle Standardwerte:"
  },
  "必填：任务描述或提问内容": {
    "en": "Required: task description or prompt",
    "ja": "必須: タスク説明または質問内容",
    "ko": "필수: 작업 설명 또는 질문 내용",
    "es": "Obligatorio: descripción de la tarea o pregunta",
    "fr": "Requis : description de la tâche ou question",
    "de": "Erforderlich: Aufgabenbeschreibung oder Frage"
  },
  "必填：会话 ID（c_xxx）、gemini.google.com 会话链接或 share.gemini.google 分享短链": {
    "en": "Required: conversation ID (`c_xxx`), `gemini.google.com` URL, or `share.gemini.google` share link",
    "ja": "必須: セッション ID（`c_xxx`）、`gemini.google.com` 会話 URL、または `share.gemini.google` 共有リンク",
    "ko": "필수: 세션 ID(`c_xxx`), `gemini.google.com` 대화 URL 또는 `share.gemini.google` 공유 링크",
    "es": "Obligatorio: ID de conversación (`c_xxx`), URL de `gemini.google.com` o enlace `share.gemini.google`",
    "fr": "Requis : ID de session (`c_xxx`), URL `gemini.google.com` ou lien `share.gemini.google`",
    "de": "Erforderlich: Konversations-ID (`c_xxx`), `gemini.google.com`-URL oder `share.gemini.google`-Link"
  },
  "必填：本轮用户输入或主 Agent 执行本地工具后的回传信息": {
    "en": "Required: user message for this turn or local tool results returned by the host agent",
    "ja": "必須: このターンのユーザー入力、またはメインエージェントが実行したローカルツール結果",
    "ko": "필수: 이번 턴의 사용자 입력 또는 호스트 에이전트의 로컬 도구 실행 결과",
    "es": "Obligatorio: entrada del usuario en este turno o resultado de herramientas locales del agente principal",
    "fr": "Requis : message utilisateur de ce tour ou retour d'outils locaux de l'agent principal",
    "de": "Erforderlich: Nutzereingabe dieser Runde oder lokale Tool-Ergebnisse des Host-Agenten"
  },
  "必填：目标任务 ID": {
    "en": "Required: target task ID",
    "ja": "必須: 対象タスク ID",
    "ko": "필수: 대상 작업 ID",
    "es": "Obligatorio: ID de la tarea destino",
    "fr": "Requis : ID de la tâche cible",
    "de": "Erforderlich: Ziel-Task-ID"
  },
  "必填：要终止的任务 ID": {
    "en": "Required: task ID to cancel",
    "ja": "必須: 停止するタスク ID",
    "ko": "필수: 종료할 작업 ID",
    "es": "Obligatorio: ID de la tarea a cancelar",
    "fr": "Requis : ID de la tâche à annuler",
    "de": "Erforderlich: abzubrechende Task-ID"
  },
  "快捷操作: /gw start [端口] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy": {
    "en": "Quick actions: /gw start [port] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy",
    "ja": "クイック操作: /gw start [ポート] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy",
    "ko": "빠른 작업: /gw start [포트] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy",
    "es": "Acciones rápidas: /gw start [puerto] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy",
    "fr": "Actions rapides : /gw start [port] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy",
    "de": "Schnellaktionen: /gw start [Port] · /gw stop · /gw key · /gw rotate · /gw snippet · /gw copy"
  },
  "快捷键: Shift+Tab 换 effort · Ctrl+O 切换 thinking · \"\"\" 多行 · Ctrl+C 中断": {
    "en": "Shortcuts: Shift+Tab effort · Ctrl+O thinking · \"\"\" multi-line · Ctrl+C interrupt",
    "ja": "ショートカット: Shift+Tab 強度切替 · Ctrl+O 思考表示 · \"\"\" 複数行 · Ctrl+C 中断",
    "ko": "단축키: Shift+Tab effort 전환 · Ctrl+O thinking 전환 · \"\"\" 여러 줄 · Ctrl+C 중단",
    "es": "Atajos: Shift+Tab effort · Ctrl+O thinking · \"\"\" multilínea · Ctrl+C interrumpir",
    "fr": "Raccourcis : Shift+Tab effort · Ctrl+O thinking · \"\"\" multiligne · Ctrl+C interrompre",
    "de": "Kürzel: Shift+Tab Effort · Ctrl+O Thinking · \"\"\" Mehrzeilig · Ctrl+C Abbrechen"
  },
  "快捷键: Shift+Tab 换 effort · Ctrl+O 切换 thinking · \"\"\" 多行块 · Ctrl+C 中断流式": {
    "en": "Shortcuts: Shift+Tab effort · Ctrl+O thinking · \"\"\" multi-line block · Ctrl+C stop stream",
    "ja": "ショートカット: Shift+Tab 強度切替 · Ctrl+O 思考表示 · \"\"\" 複数行ブロック · Ctrl+C ストリーム中断",
    "ko": "단축키: Shift+Tab effort 전환 · Ctrl+O thinking 전환 · \"\"\" 여러 줄 블록 · Ctrl+C 스트림 중단",
    "es": "Atajos: Shift+Tab effort · Ctrl+O thinking · \"\"\" bloque multilínea · Ctrl+C cortar stream",
    "fr": "Raccourcis : Shift+Tab effort · Ctrl+O thinking · \"\"\" bloc multiligne · Ctrl+C arrêter le flux",
    "de": "Kürzel: Shift+Tab Effort · Ctrl+O Thinking · \"\"\" Mehrzeilenblock · Ctrl+C Stream stoppen"
  },
  "快捷键: 触控板/滚轮/↑↓ 滚动历史 · Option+↑↓ 翻输入历史 · Shift+Tab 换effort · Ctrl+O 思考 · Ctrl+P 面板": {
    "en": "Shortcuts: Trackpad/Wheel/↑↓ scroll · Option+↑↓ prompt history · Shift+Tab effort · Ctrl+O thoughts · Ctrl+P picker",
    "ja": "ショートカット: トラックパッド/↑↓ 履歴スクロール · Option+↑↓ 入力履歴 · Shift+Tab 強度 · Ctrl+O 思考 · Ctrl+P パネル",
    "ko": "단축키: 트랙패드/휠/↑↓ 기록 스크롤 · Option+↑↓ 입력 기록 · Shift+Tab effort · Ctrl+O 사고 · Ctrl+P 패널",
    "es": "Atajos: Trackpad/↑↓ desplazar · Option+↑↓ historial · Shift+Tab effort · Ctrl+O pensamiento · Ctrl+P panel",
    "fr": "Raccourcis : Pavé tactile/↑↓ défiler · Option+↑↓ historique · Shift+Tab effort · Ctrl+O réflexion · Ctrl+P panneau",
    "de": "Kürzel: Trackpad/↑↓ Verlauf · Option+↑↓ Eingabeverlauf · Shift+Tab Effort · Ctrl+O Gedanken · Ctrl+P Panel"
  },
  "快速调用示例": {
    "en": "Quick Invocation Examples",
    "ja": "クイック呼び出し例",
    "ko": "빠른 호출 예제",
    "es": "Ejemplos rápidos de invocación",
    "fr": "Exemples rapides d'appel",
    "de": "Schnelle Aufrufbeispiele"
  },
  "忽略当前剪贴板旧内容，强制等待下一次新复制": {
    "en": "Ignore existing clipboard content and wait for a fresh copy",
    "ja": "現在のクリップボード内容を無視し、新しいコピーを待機",
    "ko": "현재 클립보드의 이전 내용을 무시하고 다음 새 복사 대기",
    "es": "Ignorar contenido actual del portapapeles y esperar nueva copia",
    "fr": "Ignorer le contenu actuel du presse-papiers et attendre une nouvelle copie",
    "de": "Aktuellen Zwischenablageinhalt ignorieren und auf neues Kopieren warten"
  },
  "思考 ·": {
    "en": " thoughts ·",
    "ja": " 思考 ·",
    "ko": " 사고 ·",
    "es": " pensar ·",
    "fr": " pensée ·",
    "de": " Gedanken ·"
  },
  " 思考 · ": {
    "en": " thoughts · ",
    "ja": " 思考 · ",
    "ko": " 사고 · ",
    "es": " pensar · ",
    "fr": " pensée · ",
    "de": " Gedanken · "
  },
  "思考强度: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)": {
    "en": "Thinking effort: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    "ja": "思考強度: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    "ko": "사고 강도: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    "es": "Intensidad de pensamiento: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    "fr": "Intensité de réflexion : auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)",
    "de": "Denkintensität: auto / low(standard) / medium / high(extended) / max(xhigh/deep-think)"
  },
  "思考摘要:": {
    "en": "Thinking summary:",
    "ja": "思考要約:",
    "ko": "사고 요약:",
    "es": "Resumen de pensamiento:",
    "fr": "Résumé de réflexion :",
    "de": "Gedankenzusammenfassung:"
  },
  "思考过程:": {
    "en": "Thinking:",
    "ja": "思考プロセス:",
    "ko": "사고 과정:",
    "es": "Proceso de pensamiento:",
    "fr": "Réflexion :",
    "de": "Gedankengang:"
  },
  "思考过程显示方式: expanded(默认实时展开竖线块) / compact(单行摘要) / off(关闭)": {
    "en": "Thinking display mode: expanded (default live rail) / compact (1-line summary) / off (hidden)",
    "ja": "思考プロセス表示モード: expanded(既定の展開表示) / compact(1行要約) / off(非表示)",
    "ko": "사고 과정 표시 방식: expanded(기본 실시간 펼침) / compact(1줄 요약) / off(숨김)",
    "es": "Modo de visualización de pensamiento: expanded (expandido en vivo) / compact (1 línea) / off (oculto)",
    "fr": "Affichage de la réflexion : expanded (déplié en direct) / compact (1 ligne) / off (masqué)",
    "de": "Gedankenanzeige: expanded (Live-Ansicht) / compact (1 Zeile) / off (ausgeblendet)"
  },
  "恢复为内置默认配置": {
    "en": "Reset to built-in default configuration",
    "ja": "内蔵の既定設定に戻す",
    "ko": "내장 기본 설정으로 복원",
    "es": "Restablecer valores predeterminados",
    "fr": "Rétablir la configuration par défaut",
    "de": "Auf Standardkonfiguration zurücksetzen"
  },
  "恢复最近会话，或接续指定 ID / 网页URL / 分享链接": {
    "en": "Resume latest session, or continue a specific ID / web URL / share link",
    "ja": "直近セッションを再開、または指定 ID / Web URL / 共有リンクを継続",
    "ko": "최근 세션을 복원하거나 지정한 ID / 웹 URL / 공유 링크 이어하기",
    "es": "Retomar última sesión o continuar un ID / URL web / enlace compartido",
    "fr": "Reprendre la dernière session ou un ID / URL web / lien partagé",
    "de": "Letzte Sitzung oder bestimmte ID / Web-URL / Share-Link fortsetzen"
  },
  "恢复最近会话，或接续指定会话ID/网页URL/分享链接": {
    "en": "Resume latest session, or continue a specific ID/web URL/share link",
    "ja": "直近セッションを再開、または指定セッション ID/Web URL/共有リンクを継続",
    "ko": "최근 세션을 복원하거나 지정한 세션 ID/웹 URL/공유 링크 이어하기",
    "es": "Retomar última sesión o continuar un ID/URL web/enlace compartido",
    "fr": "Reprendre la dernière session ou un ID/URL web/lien partagé",
    "de": "Letzte Sitzung oder bestimmte Sitzungs-ID/Web-URL/Share-Link fortsetzen"
  },
  "或在会话中途无损热切模型、绑定历史对话与关闭转发。": {
    "en": "or seamlessly hot-switch models mid-session, bind conversation history, and disable forwarding.",
    "ja": "または会話途中でモデルを無損失で即時切替、履歴会話の紐付け、転送オフを行います。",
    "ko": "또는 대화 도중 손실 없이 모델을 전환하고 이전 대화를 바인딩하거나 전달을 끕니다.",
    "es": "o cambia de modelo sin pérdida a mitad de sesión, vincula conversaciones y apaga el reenvío.",
    "fr": "ou changez de modèle à chaud sans perte, liez un historique ou désactivez le relais.",
    "de": "oder wechseln Sie Modelle nahtlos mitten im Gespräch, binden Verläufe oder deaktivieren das Relay."
  },
  "打印 Vertex REST curl 示例": {
    "en": "Print Vertex REST curl example",
    "ja": "Vertex REST curl 例を表示",
    "ko": "Vertex REST curl 예제 출력",
    "es": "Mostrar ejemplo curl de Vertex REST",
    "fr": "Afficher un exemple curl Vertex REST",
    "de": "Vertex-REST-curl-Beispiel ausgeben"
  },
  "打印 Vertex curl / Python / Node / env 示例": {
    "en": "Print Vertex curl / Python / Node / env snippets",
    "ja": "Vertex curl / Python / Node / env コード例を表示",
    "ko": "Vertex curl / Python / Node / env 예제 출력",
    "es": "Mostrar ejemplos Vertex de curl / Python / Node / env",
    "fr": "Afficher les exemples Vertex curl / Python / Node / env",
    "de": "Vertex-Beispiele für curl / Python / Node / env ausgeben"
  },
  "打印官方 google-genai Python SDK 示例": {
    "en": "Print official google-genai Python SDK snippet",
    "ja": "公式 google-genai Python SDK 例を表示",
    "ko": "공식 google-genai Python SDK 예제 출력",
    "es": "Mostrar ejemplo oficial del SDK Python google-genai",
    "fr": "Afficher l'exemple officiel du SDK Python google-genai",
    "de": "Offizielles google-genai-Python-SDK-Beispiel ausgeben"
  },
  "打印脱敏后的可复现 curl 命令": {
    "en": "Print redacted reproducible curl command",
    "ja": "マスク済みの再現可能な curl コマンドを表示",
    "ko": "민감 정보가 마스킹된 재현 가능 curl 명령 출력",
    "es": "Mostrar comando curl reproducible con secretos ocultos",
    "fr": "Afficher la commande curl reproductible anonymisée",
    "de": "Maskierten reproduzierbaren curl-Befehl ausgeben"
  },
  "打开交互选择面板（或 /pick <编号> 快速选推荐选项）": {
    "en": "Open interactive picker panel (or `/pick <index>` to quick-pick an option)",
    "ja": "対話選択パネルを開く（または `/pick <番号>` で候補を即選択）",
    "ko": "대화형 선택 패널 열기 (또는 `/pick <번호>`로 추천 옵션 빠른 선택)",
    "es": "Abrir panel de selección interactiva (o `/pick <núm>` para elegir rápido)",
    "fr": "Ouvrir le panneau de choix interactif (ou `/pick <n°>` pour sélection rapide)",
    "de": "Interaktives Auswahlpanel öffnen (oder `/pick <Nr>` für Schnellwahl)"
  },
  "打开或按编号选择最近一轮的交互选项/确认卡片": {
    "en": "Open or pick by index from the latest turn's options / confirmation card",
    "ja": "直近ターンの選択肢・確認カードを開く、または番号で選択",
    "ko": "최근 턴의 대화형 옵션/확인 카드를 열거나 번호로 선택",
    "es": "Abrir o elegir por número las opciones/tarjeta del último turno",
    "fr": "Ouvrir ou choisir par numéro une option/carte du dernier tour",
    "de": "Optionen/Bestätigungskarte der letzten Runde öffnen oder per Nummer wählen"
  },
  "执行动作: install(安装) / uninstall(卸载) / status(状态) / build(仅导出插件目录)": {
    "en": "Action: install / uninstall / status / build (export plugin directory only)",
    "ja": "操作: install(導入) / uninstall(削除) / status(状態) / build(プラグイン出力のみ)",
    "ko": "동작: install(설치) / uninstall(제거) / status(상태) / build(플러그인 디렉터리만 생성)",
    "es": "Acción: install(instalar) / uninstall(desinstalar) / status(estado) / build(solo generar directorio)",
    "fr": "Action : install(installer) / uninstall(désinstaller) / status(état) / build(exporter le dossier)",
    "de": "Aktion: install(installieren) / uninstall(entfernen) / status(Status) / build(nur Plugin-Ordner erzeugen)"
  },
  "执行阶段:": {
    "en": "Execution stages:",
    "ja": "実行フェーズ:",
    "ko": "실행 단계:",
    "es": "Etapas de ejecución:",
    "fr": "Étapes d'exécution :",
    "de": "Ausführungsphasen:"
  },
  "折叠为单行思考摘要": {
    "en": "Collapsed 1-line thinking summary",
    "ja": "1行の思考要約に折りたたみ",
    "ko": "한 줄 사고 요약으로 접기",
    "es": "Resumen de pensamiento plegado en 1 línea",
    "fr": "Résumé de réflexion replié sur 1 ligne",
    "de": "Auf einzeilige Gedankenzusammenfassung einklappen"
  },
  "折叠为单行摘要": {
    "en": "Collapsed 1-line summary",
    "ja": "1行要約に折りたたみ",
    "ko": "한 줄 요약으로 접기",
    "es": "Resumen plegado en 1 línea",
    "fr": "Résumé replié sur 1 ligne",
    "de": "Einzeilige Zusammenfassung"
  },
  "拉取会话列表失败": {
    "en": "Failed to Fetch Sessions",
    "ja": "セッション一覧の取得失敗",
    "ko": "세션 목록 가져오기 실패",
    "es": "Error al obtener lista de sesiones",
    "fr": "Échec de récupération des sessions",
    "de": "Sitzungsliste konnte nicht geladen werden"
  },
  "拉取最近轮数": {
    "en": "Number of recent turns to fetch",
    "ja": "取得する直近ターン数",
    "ko": "가져올 최근 대화 턴 수",
    "es": "Número de turnos recientes a obtener",
    "fr": "Nombre de tours récents à récupérer",
    "de": "Anzahl der abzurufenden letzten Runden"
  },
  "拉取条数（默认 10）": {
    "en": "Number of conversations to fetch (default: 10)",
    "ja": "取得件数（既定: 10）",
    "ko": "가져올 항목 수 (기본값: 10)",
    "es": "Cantidad de elementos a obtener (por defecto: 10)",
    "fr": "Nombre d'éléments à récupérer (défaut : 10)",
    "de": "Anzahl abzurufender Einträge (Standard: 10)"
  },
  "拉取网页历史会话失败": {
    "en": "Failed to Fetch Web History",
    "ja": "Web 履歴セッション取得失敗",
    "ko": "웹 대화 기록 가져오기 실패",
    "es": "Error al obtener historial web",
    "fr": "Échec de récupération de l'historique web",
    "de": "Web-Verlauf konnte nicht geladen werden"
  },
  "持久化写入 profile: agx connect codex --write  (随后用 `AGX_API_KEY=... codex -p agx` 启动)": {
    "en": "Persist to profile:     agx connect codex --write  (then run `AGX_API_KEY=... codex -p agx`)",
    "ja": "プロファイルへ保存:    agx connect codex --write  (その後 `AGX_API_KEY=... codex -p agx` で起動)",
    "ko": "프로필 영구 저장:      agx connect codex --write  (이후 `AGX_API_KEY=... codex -p agx` 실행)",
    "es": "Guardar en perfil:          agx connect codex --write  (luego inicia con `AGX_API_KEY=... codex -p agx`)",
    "fr": "Écrire dans le profil : agx connect codex --write  (puis lancer `AGX_API_KEY=... codex -p agx`)",
    "de": "Im Profil speichern:    agx connect codex --write  (danach mit `AGX_API_KEY=... codex -p agx` starten)"
  },
  "指定 Google 多账号编号（如 0 / 1）": {
    "en": "Specify Google multi-account slot index (e.g. 0 / 1)",
    "ja": "Google マルチアカウント番号を指定（例: 0 / 1）",
    "ko": "Google 다중 계정 슬롯 번호 지정 (예: 0 / 1)",
    "es": "Especificar índice multicuenta de Google (ej. 0 / 1)",
    "fr": "Spécifier l'index multicompte Google (ex. 0 / 1)",
    "de": "Google-Multikonto-Index angeben (z. B. 0 / 1)"
  },
  "指定 routingVariantId": {
    "en": "Specify routingVariantId"
  },
  "指定初始模型（如 gemini-4-carbon-max / gemini-4-neon-xhigh）": {
    "en": "Specify initial model (e.g. `gemini-4-carbon-max` / `gemini-4-neon-xhigh`)",
    "ja": "初期モデルを指定（例: `gemini-4-carbon-max` / `gemini-4-neon-xhigh`）",
    "ko": "초기 모델 지정 (예: `gemini-4-carbon-max` / `gemini-4-neon-xhigh`)",
    "es": "Especificar modelo inicial (ej. `gemini-4-carbon-max` / `gemini-4-neon-xhigh`)",
    "fr": "Spécifier le modèle initial (ex. `gemini-4-carbon-max` / `gemini-4-neon-xhigh`)",
    "de": "Startmodell angeben (z. B. `gemini-4-carbon-max` / `gemini-4-neon-xhigh`)"
  },
  "指定浏览器 Profile 名称或邮箱（如 'Default' 或 'Profile 1'，默认自动优选已登录 Profile）": {
    "en": "Specify browser profile name or email (e.g. 'Default' or 'Profile 1'; auto-picks logged-in profile by default)",
    "ja": "ブラウザのプロファイル名またはメールを指定（例: 'Default' や 'Profile 1'、既定はログイン済みを自動選択）",
    "ko": "브라우저 프로필 이름 또는 이메일 지정 (예: 'Default' 또는 'Profile 1', 기본값은 로그인된 프로필 자동 선택)",
    "es": "Especificar nombre de perfil o correo del navegador (ej. 'Default' o 'Profile 1'; autoelige el conectado)",
    "fr": "Spécifier le nom de profil ou e-mail du navigateur (ex. 'Default' ou 'Profile 1' ; sélection auto par défaut)",
    "de": "Browser-Profilname oder E-Mail angeben (z. B. 'Default' oder 'Profile 1'; wählt automatisch angemeldetes Profil)"
  },
  "指定父响应 ID": {
    "en": "Specify parent response ID"
  },
  "指定父请求 ID": {
    "en": "Specify parent request ID"
  },
  "指定要扫描的 Chromium 内核浏览器（默认 auto 自动跨浏览器探测，可通过 `agx config set auth.browser` 固定）": {
    "en": "Chromium browser to scan (default: `auto` cross-browser detection; pin via `agx config set auth.browser`)",
    "ja": "走査する Chromium 系ブラウザ（既定: `auto` 自動検出、`agx config set auth.browser` で固定可）",
    "ko": "스캔할 Chromium 계열 브라우저 지정 (기본값: `auto` 자동 탐색, `agx config set auth.browser`로 고정 가능)",
    "es": "Navegador Chromium a escanear (por defecto `auto`; fijar con `agx config set auth.browser`)",
    "fr": "Navigateur Chromium à scanner (défaut : `auto` ; fixer via `agx config set auth.browser`)",
    "de": "Zu scannender Chromium-Browser (Standard: `auto`; fixierbar per `agx config set auth.browser`)"
  },
  "按 1-based 编号选中推荐追问选项": {
    "en": "Select a suggested follow-up option by 1-based index",
    "ja": "推奨フォローアップ候補を 1 始まりの番号で選択",
    "ko": "1부터 시작하는 번호로 추천 후속 옵션 선택",
    "es": "Seleccionar una opción de seguimiento sugerida por índice (base 1)",
    "fr": "Sélectionner une suggestion de suivi par son index (à partir de 1)",
    "de": "Vorgeschlagene Folgeoption per 1-basiertem Index auswählen"
  },
  "按 Ctrl+C 优雅停止网关；可用 `agx gateway snippet --show-secrets` 复制调用代码。": {
    "en": "Press Ctrl+C to stop gateway gracefully; run `agx gateway snippet --show-secrets` to copy usage snippets.",
    "ja": "Ctrl+C でゲートウェイを安全に停止します。`agx gateway snippet --show-secrets` で呼び出しコードを取得できます。",
    "ko": "Ctrl+C로 게이트웨이를 안전하게 중지합니다. `agx gateway snippet --show-secrets`로 호출 예제를 복사할 수 있습니다.",
    "es": "Pulsa Ctrl+C para detener la pasarela; usa `agx gateway snippet --show-secrets` para ver ejemplos.",
    "fr": "Appuyez sur Ctrl+C pour arrêter la passerelle ; `agx gateway snippet --show-secrets` affiche des exemples.",
    "de": "Mit Ctrl+C sauber beenden; `agx gateway snippet --show-secrets` zeigt Aufrufbeispiele."
  },
  "按 Ctrl+P 或输入 /pick [编号] 快速发送": {
    "en": "Press Ctrl+P or type `/pick [index]` to send quickly",
    "ja": "Ctrl+P または `/pick [番号]` で即送信",
    "ko": "Ctrl+P를 누르거나 `/pick [번호]`를 입력해 바로 전송",
    "es": "Pulsa Ctrl+P o escribe `/pick [núm]` para enviar rápido",
    "fr": "Appuyez sur Ctrl+P ou tapez `/pick [n°]` pour envoyer",
    "de": "Ctrl+P drücken oder `/pick [Nr]` zum schnellen Senden eingeben"
  },
  "按 Ctrl+P 或输入 /pick 打开交互选择面板作答": {
    "en": "Press Ctrl+P or type `/pick` to open the interactive picker",
    "ja": "Ctrl+P または `/pick` で対話選択パネルを開いて回答",
    "ko": "Ctrl+P 또는 `/pick`을 입력해 대화형 선택 패널 열기",
    "es": "Pulsa Ctrl+P o escribe `/pick` para abrir el panel interactivo",
    "fr": "Appuyez sur Ctrl+P ou tapez `/pick` pour ouvrir le panneau de réponse",
    "de": "Ctrl+P drücken oder `/pick` eingeben, um das Auswahlpanel zu öffnen"
  },
  "按 JTI 立即吊销某个未过期的子令牌": {
    "en": "Immediately revoke an active child token by JTI",
    "ja": "JTI を指定して有効期限内のサブトークンを即時失効",
    "ko": "JTI로 만료 전 하위 토큰을 즉시 폐기",
    "es": "Revocar de inmediato un subtoken activo por su JTI",
    "fr": "Révoquer immédiatement un sous-jeton actif par son JTI",
    "de": "Aktives Sub-Token anhand seiner JTI sofort widerrufen"
  },
  "按当前账号可用模型生成并安装 `/gemini-web*` 下拉直选菜单与 `flash_lite` Subagent 省配额转发插件": {
    "en": "Generate and install `/gemini-web*` dropdown model selectors and `flash_lite` Subagent quota-saving relay plugin for your account's live models",
    "ja": "アカウントの利用可能モデルに合わせて `/gemini-web*` ドロップダウンメニューと軽量 `flash_lite` Subagent 省枠転送プラグインを生成・導入",
    "ko": "현재 계정에서 사용 가능한 모델에 맞춰 `/gemini-web*` 드롭다운 선택 메뉴와 `flash_lite` Subagent 쿼터 절약 플러그인 생성 및 설치",
    "es": "Generar e instalar menús desplegables `/gemini-web*` y el plugin Subagent ligero `flash_lite` según los modelos de tu cuenta",
    "fr": "Générer et installer les menus déroulants `/gemini-web*` et l'extension relais Subagent `flash_lite` adaptés à votre compte",
    "de": "`/gemini-web*`-Dropdown-Menüs und kontingentsparendes `flash_lite`-Subagent-Relay-Plugin für Ihre Kontomodelle installieren"
  },
  "推荐后续方向": {
    "en": "Suggested Next Steps",
    "ja": "次の候補アクション",
    "ko": "추천 후속 방향",
    "es": "Siguientes pasos sugeridos",
    "fr": "Pistes suivantes suggérées",
    "de": "Vorgeschlagene nächste Schritte"
  },
  "推荐后续追问：": {
    "en": "Suggested follow-ups:",
    "ja": "おすすめの質問：",
    "ko": "추천 후속 질문:",
    "es": "Preguntas de seguimiento sugeridas:",
    "fr": "Questions de suivi suggérées :",
    "de": "Vorgeschlagene Anschlussfragen:"
  },
  "推荐后续选项：": {
    "en": "Suggested options:",
    "ja": "おすすめ選択肢：",
    "ko": "추천 후속 옵션:",
    "es": "Opciones sugeridas:",
    "fr": "Options suggérées :",
    "de": "Vorgeschlagene Optionen:"
  },
  "提示": {
    "en": "Notice",
    "ja": "案内",
    "ko": "안내",
    "es": "Aviso",
    "fr": "Info",
    "de": "Hinweis"
  },
  "提示: 在另一终端运行 `agx mcp-http token --ttl 30m` 签发短期云端接入令牌；按 Ctrl+C 停止。": {
    "en": "Tip: Run `agx mcp-http token --ttl 30m` in another terminal to mint a short-lived cloud token; press Ctrl+C to stop.",
    "ja": "ヒント: 別ターミナルで `agx mcp-http token --ttl 30m` を実行すると短期トークンを発行できます（Ctrl+C で停止）。",
    "ko": "팁: 다른 터미널에서 `agx mcp-http token --ttl 30m`을 실행해 단기 토큰을 발급하세요 (Ctrl+C로 중지).",
    "es": "Consejo: Ejecuta `agx mcp-http token --ttl 30m` en otra terminal para emitir un token temporal; Ctrl+C para detener.",
    "fr": "Astuce : Lancez `agx mcp-http token --ttl 30m` dans un autre terminal pour créer un jeton court ; Ctrl+C pour arrêter.",
    "de": "Tipp: In einem anderen Terminal `agx mcp-http token --ttl 30m` für ein Kurzzeit-Token ausführen; Ctrl+C zum Beenden."
  },
  "提示: 本地尚无历史会话记录，已自动开启新会话。": {
    "en": "Notice: No local conversation history found; started a new session.",
    "ja": "案内: ローカル履歴がないため、新規セッションを開始しました。",
    "ko": "안내: 로컬 대화 기록이 없어 자동으로 새 세션을 시작했습니다.",
    "es": "Aviso: Sin historial local; se inició una nueva sesión.",
    "fr": "Info : Aucun historique local ; nouvelle session démarrée.",
    "de": "Hinweis: Kein lokaler Verlauf vorhanden; neue Sitzung gestartet."
  },
  "提示: 本地网关当前未运行，使用前请执行 `agx gateway start --daemon`（或加 `--start`）。": {
    "en": "Tip: Local gateway is not running yet; run `agx gateway start --daemon` (or add `--start`) before use.",
    "ja": "ヒント: ローカルゲートウェイは未起動です。利用前に `agx gateway start --daemon`（または `--start` 追加）を実行してください。",
    "ko": "팁: 로컬 게이트웨이가 실행 중이 아닙니다. 사용 전 `agx gateway start --daemon`(또는 `--start`)을 실행하세요.",
    "es": "Consejo: La pasarela local no está activa; ejecuta `agx gateway start --daemon` (o añade `--start`).",
    "fr": "Astuce : La passerelle locale n'est pas démarrée ; lancez `agx gateway start --daemon` (ou ajoutez `--start`).",
    "de": "Tipp: Lokales Gateway läuft nicht; vorab `agx gateway start --daemon` (oder `--start`) ausführen."
  },
  "提示词不能为空。": {
    "en": "Prompt cannot be empty.",
    "ja": "プロンプトを入力してください。",
    "ko": "프롬프트는 비워 둘 수 없습니다.",
    "es": "El prompt no puede estar vacío.",
    "fr": "Le prompt ne peut pas être vide.",
    "de": "Der Prompt darf nicht leer sein."
  },
  "提问 / 命令": {
    "en": "Prompt / Command",
    "ja": "質問 / コマンド",
    "ko": "질문 / 명령",
    "es": "Pregunta / Comando",
    "fr": "Question / Commande",
    "de": "Frage / Befehl"
  },
  "提问或输入 / 命令": {
    "en": "Ask a question or type / for commands",
    "ja": "質問を入力、または / でコマンド",
    "ko": "질문 입력 또는 / 명령어",
    "es": "Pregunta o escribe / para comandos",
    "fr": "Posez une question ou tapez /",
    "de": "Frage stellen oder / für Befehle"
  },
  "插件未安装": {
    "en": "plugin not installed",
    "ja": "プラグイン未導入",
    "ko": "플러그인 미설치",
    "es": "plugin no instalado",
    "fr": "extension non installée",
    "de": "Plugin nicht installiert"
  },
  "操作确认": {
    "en": "Action Confirmation",
    "ja": "操作の確認",
    "ko": "작업 확인",
    "es": "Confirmación de acción",
    "fr": "Confirmation d'action",
    "de": "Aktionsbestätigung"
  },
  "支持协议接口:        /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+双向工具调用)": {
    "en": "Supported endpoints:   /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+bi-directional tool calls)",
    "ja": "対応エンドポイント:    /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+双方向ツール呼出)",
    "ko": "지원 프로토콜 엔드포인트: /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+양방향 도구 호출)",
    "es": "Endpoints compatibles: /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+tool calling)",
    "fr": "Points d'accès :       /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+tool calling)",
    "de": "Unterstützte Endpunkte: /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+Tool-Calling)"
  },
  "支持的 --effort / -e 思考强度档位": {
    "en": "Supported `--effort` / `-e` Thinking Effort Levels",
    "ja": "対応する `--effort` / `-e` 思考強度レベル",
    "ko": "지원되는 `--effort` / `-e` 사고 강도 단계",
    "es": "Niveles de intensidad `--effort` / `-e` admitidos",
    "fr": "Niveaux d'intensité `--effort` / `-e` pris en charge",
    "de": "Unterstützte `--effort`- / `-e`-Denkintensitätsstufen"
  },
  "支持的 --model / -m 模型类别别名（含真实模型代号直选）": {
    "en": "Supported `--model` / `-m` Model Aliases (including live model names)",
    "ja": "対応する `--model` / `-m` モデル別名（実モデル名の直接指定を含む）",
    "ko": "지원되는 `--model` / `-m` 모델 별칭 (실제 모델명 직접 지정 포함)",
    "es": "Alias de modelos `--model` / `-m` admitidos (incluye nombres reales)",
    "fr": "Alias de modèles `--model` / `-m` pris en charge (noms réels inclus)",
    "de": "Unterstützte `--model`- / `-m`-Modellaliase (inkl. direkter Modellnamen)"
  },
  "支持鉴权: x-goog-api-key | ?key= | Authorization: Bearer <key>": {
    "en": "Auth headers: x-goog-api-key | ?key= | Authorization: Bearer <key>",
    "ja": "対応認証: x-goog-api-key | ?key= | Authorization: Bearer <key>",
    "ko": "지원 인증: x-goog-api-key | ?key= | Authorization: Bearer <key>",
    "es": "Autenticación: x-goog-api-key | ?key= | Authorization: Bearer <key>",
    "fr": "Authentification : x-goog-api-key | ?key= | Authorization: Bearer <key>",
    "de": "Authentifizierung: x-goog-api-key | ?key= | Authorization: Bearer <key>"
  },
  "支持鉴权方式:        Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=": {
    "en": "Supported auth:        Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=",
    "ja": "対応認証方式:          Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=",
    "ko": "지원 인증 방식:        Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=",
    "es": "Autenticación admitida: Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=",
    "fr": "Auth prise en charge : Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key=",
    "de": "Authentifizierung:     Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key="
  },
  "新 API Key:": {
    "en": "New API Key:",
    "ja": "新しい API キー:",
    "ko": "새 API Key:",
    "es": "Nueva clave API:",
    "fr": "Nouvelle clé API :",
    "de": "Neuer API-Key:"
  },
  "新会话": {
    "en": "New session",
    "ja": "新規セッション",
    "ko": "새 세션",
    "es": "Nueva sesión",
    "fr": "Nouvelle session",
    "de": "Neue Sitzung"
  },
  "新增一个 Vertex API Key": {
    "en": "Create an additional Vertex API key",
    "ja": "Vertex API キーを追加作成",
    "ko": "새 Vertex API Key 추가 생성",
    "es": "Crear una clave API Vertex adicional",
    "fr": "Créer une clé API Vertex supplémentaire",
    "de": "Zusätzlichen Vertex-API-Key erstellen"
  },
  "方案 B 握手 URL 模板（含 $httpHeaders，已含签名与 4 个 -bin 头）:": {
    "en": "Plan B WebChannel handshake URL template (with $httpHeaders, signature, and 4 -bin headers):"
  },
  "无": {
    "en": "none",
    "ja": "なし",
    "ko": "없음",
    "es": "ninguno",
    "fr": "aucun",
    "de": "keine"
  },
  "无效参数": {
    "en": "Invalid Parameter",
    "ja": "無効なパラメータ",
    "ko": "잘못된 매개변수",
    "es": "Parámetro inválido",
    "fr": "Paramètre invalide",
    "de": "Ungültiger Parameter"
  },
  "无效参数，可选: auto / plain / raw": {
    "en": "Invalid option; choose from: auto / plain / raw",
    "ja": "無効な指定です。選択可: auto / plain / raw",
    "ko": "잘못된 인자입니다. 선택 가능: auto / plain / raw",
    "es": "Opción inválida; elige: auto / plain / raw",
    "fr": "Option invalide ; choix : auto / plain / raw",
    "de": "Ungültige Option; wählbar: auto / plain / raw"
  },
  "无效子模式": {
    "en": "Invalid Sub-mode",
    "ja": "無効なサブモード",
    "ko": "잘못된 하위 모드",
    "es": "Submodo inválido",
    "fr": "Sous-mode invalide",
    "de": "Ungültiger Untermodus"
  },
  "无效子模式，可选: auto / remy / janus / vesper / chat": {
    "en": "Invalid sub-mode; choose from: auto / remy / janus / vesper / chat",
    "ja": "無効なサブモードです。選択可: auto / remy / janus / vesper / chat",
    "ko": "잘못된 하위 모드입니다. 선택 가능: auto / remy / janus / vesper / chat",
    "es": "Submodo inválido; elige: auto / remy / janus / vesper / chat",
    "fr": "Sous-mode invalide ; choix : auto / remy / janus / vesper / chat",
    "de": "Ungültiger Untermodus; wählbar: auto / remy / janus / vesper / chat"
  },
  "无效思考模式，可选: expanded / compact / off / on": {
    "en": "Invalid thinking mode; choose from: expanded / compact / off / on",
    "ja": "無効な思考モードです。選択可: expanded / compact / off / on",
    "ko": "잘못된 사고 모드입니다. 선택 가능: expanded / compact / off / on",
    "es": "Modo inválido; elige: expanded / compact / off / on",
    "fr": "Mode invalide ; choix : expanded / compact / off / on",
    "de": "Ungültiger Modus; wählbar: expanded / compact / off / on"
  },
  "无效的 task_id（仅允许 8-64 位小写字母、数字、下划线或连字符）。": {
    "en": "Invalid `task_id` (must be 8-64 lowercase letters, digits, underscores, or hyphens)."
  },
  "无效的令牌 JTI（应为 6-32 位十六进制字符串）。": {
    "en": "Invalid token JTI (expected 6-32 hex characters)."
  },
  "无效秒数": {
    "en": "Invalid Seconds",
    "ja": "無効な秒数",
    "ko": "잘못된 초 값",
    "es": "Segundos inválidos",
    "fr": "Secondes invalides",
    "de": "Ungültige Sekundenzahl"
  },
  "无效编号，已取消选择。": {
    "en": "Invalid index; selection cancelled.",
    "ja": "無効な番号です。選択をキャンセルしました。",
    "ko": "잘못된 번호입니다. 선택을 취소했습니다.",
    "es": "Número inválido; selección cancelada.",
    "fr": "Numéro invalide ; sélection annulée.",
    "de": "Ungültige Nummer; Auswahl abgebrochen."
  },
  "无效通道": {
    "en": "Invalid Transport",
    "ja": "無効なチャネル",
    "ko": "잘못된 채널",
    "es": "Canal inválido",
    "fr": "Canal invalide",
    "de": "Ungültiger Kanal"
  },
  "无效通道，可选: http / webchannel": {
    "en": "Invalid transport; choose from: http / webchannel",
    "ja": "無効なチャネルです。選択可: http / webchannel",
    "ko": "잘못된 채널입니다. 선택 가능: http / webchannel",
    "es": "Canal inválido; elige: http / webchannel",
    "fr": "Canal invalide ; choix : http / webchannel",
    "de": "Ungültiger Kanal; wählbar: http / webchannel"
  },
  "旧 Cookie 已被 Google 轮换失效（MaZiqc 返回未授权空列表）。": {
    "en": "Previous Google cookies have expired or rotated (MaZiqc returned an unauthorized empty list)."
  },
  "是否包含非 Agent 的全部普通网页会话": {
    "en": "Whether to include all regular non-Agent Gemini Web conversations",
    "ja": "Agent 以外の通常の全 Web 会話も含めるか",
    "ko": "Agent 외의 일반 웹 대화도 모두 포함할지 여부",
    "es": "Incluir también las conversaciones web estándar no-Agent",
    "fr": "Inclure également les conversations web standard non-Agent",
    "de": "Auch reguläre Nicht-Agent-Web-Konversationen einbeziehen"
  },
  "是否联网重新同步并验证登录态（默认 false）": {
    "en": "Whether to re-sync and verify login status online (default: `false`)",
    "ja": "オンラインで再同期してログイン状態を検証するか（既定: `false`）",
    "ko": "온라인으로 재동기화하여 로그인 상태를 검증할지 여부 (기본값: `false`)",
    "es": "Resincronizar y verificar sesión en línea (por defecto: `false`)",
    "fr": "Resynchroniser et vérifier la session en ligne (défaut : `false`)",
    "de": "Anmeldestatus online neu synchronisieren und prüfen (Standard: `false`)"
  },
  "是否返回思考过程摘要": {
    "en": "Whether to include thinking process summaries",
    "ja": "思考プロセスの要約を含めるか",
    "ko": "사고 과정 요약을 반환할지 여부",
    "es": "Incluir resúmenes del proceso de pensamiento",
    "fr": "Inclure les résúmenes de réflexion",
    "de": "Gedankenzusammenfassungen mit zurückgeben"
  },
  "显式指定 16 位十六进制 requestedModeId": {
    "en": "Explicitly specify 16-hex requestedModeId"
  },
  "显式指定多账号槽位编号（默认自动从 cURL 识别或 0）": {
    "en": "Explicitly specify multi-account `authuser` slot (auto-detected from cURL or 0 by default)",
    "ja": "マルチアカウント番号を明示指定（既定は cURL から自動判定または 0）",
    "ko": "다중 계정 슬롯 번호 명시 지정 (기본값: cURL에서 자동 감지 또는 0)",
    "es": "Especificar ranura multicuenta (por defecto se detecta del cURL o 0)",
    "fr": "Spécifier l'index multicompte (auto-détecté depuis cURL ou 0 par défaut)",
    "de": "Multikonto-Slot explizit angeben (Standard: aus cURL erkannt oder 0)"
  },
  "显示含凭据的代理 URL 明文": {
    "en": "Show proxy URLs containing credentials in plaintext",
    "ja": "認証情報を含むプロキシ URL をマスクせず表示",
    "ko": "자격 증명이 포함된 프록시 URL 평문 표시",
    "es": "Mostrar URL de proxy con credenciales sin ocultar",
    "fr": "Afficher en clair les URL proxy contenant des identifiants",
    "de": "Proxy-URLs mit Zugangsdaten im Klartext anzeigen"
  },
  "显示完整 Vertex API Key（或 /gw key new/rotate）": {
    "en": "Show full Vertex API key (or `/gw key new/rotate`)",
    "ja": "Vertex API キー全体を表示（または `/gw key new/rotate`）",
    "ko": "전체 Vertex API Key 표시 (또는 `/gw key new/rotate`)",
    "es": "Mostrar clave API Vertex completa (o `/gw key new/rotate`)",
    "fr": "Afficher la clé API Vertex complète (ou `/gw key new/rotate`)",
    "de": "Vollständigen Vertex-API-Key anzeigen (oder `/gw key new/rotate`)"
  },
  "显示完整隐藏路径与主密钥": {
    "en": "Display full secret path and master key",
    "ja": "隠しパス全体とマスターキーを表示",
    "ko": "전체 비밀 경로 및 마스터 키 표시",
    "es": "Mostrar ruta secreta completa y clave maestra",
    "fr": "Afficher le chemin secret complet et la clé maître",
    "de": "Vollständigen Geheimpfad und Master-Key anzeigen"
  },
  "显示当前 Vertex API Key": {
    "en": "Show current Vertex API key",
    "ja": "現在の Vertex API キーを表示",
    "ko": "현재 Vertex API Key 표시",
    "es": "Mostrar clave API Vertex actual",
    "fr": "Afficher la clé API Vertex actuelle",
    "de": "Aktuellen Vertex-API-Key anzeigen"
  },
  "显示当前完整 Vertex API Key": {
    "en": "Show full current Vertex API key",
    "ja": "現在の完全な Vertex API キーを表示",
    "ko": "현재 전체 Vertex API Key 표시",
    "es": "Mostrar clave API Vertex actual completa",
    "fr": "Afficher la clé API Vertex complète actuelle",
    "de": "Vollständigen aktuellen Vertex-API-Key anzeigen"
  },
  "显示明文 API Key": {
    "en": "Show unmasked API key",
    "ja": "平文 API キーを表示",
    "ko": "평문 API Key 표시",
    "es": "Mostrar clave API sin máscara",
    "fr": "Afficher la clé API en clair",
    "de": "API-Key im Klartext anzeigen"
  },
  "显示明文账号与令牌": {
    "en": "Show unmasked account email & tokens",
    "ja": "マスクなしのアカウントとトークンを表示",
    "ko": "계정 및 토큰 평문 표시",
    "es": "Mostrar cuenta y tokens sin máscara",
    "fr": "Afficher le compte et les jetons en clair",
    "de": "Konto und Tokens unmaskiert anzeigen"
  },
  "显示最近行数（默认 30）": {
    "en": "Number of recent log lines to show (default: 30)",
    "ja": "表示する直近の行数（既定: 30）",
    "ko": "표시할 최근 줄 수 (기본값: 30)",
    "es": "Líneas recientes a mostrar (por defecto: 30)",
    "fr": "Nombre de lignes récentes à afficher (défaut : 30)",
    "de": "Anzahl letzter Zeilen anzeigen (Standard: 30)"
  },
  "普通去符号，真实文档表格保留": {
    "en": "Clean chat markers while keeping real Markdown docs & tables",
    "ja": "通常の装飾記号を整形し、文書や表は保持",
    "ko": "일반 기호는 정제하고 실제 문서 및 표는 유지",
    "es": "Limpiar marcas en chat conservando documentos y tablas reales",
    "fr": "Nettoyer le chat tout en gardant les vrais tableaux et documents",
    "de": "Chat-Symbole bereinigen, echte Dokumente & Tabellen erhalten"
  },
  "普通清洗，文档表格原样保留": {
    "en": "Clean chat markers; preserve document tables",
    "ja": "通常整形（文書・表はそのまま保持）",
    "ko": "일반 정제 (문서 및 표 원본 유지)",
    "es": "Limpieza normal conservando tablas y documentos",
    "fr": "Nettoyage standard en conservant documents et tableaux",
    "de": "Standardbereinigung; Dokumente & Tabellen bleiben erhalten"
  },
  "最近一条回复中没有代码块": {
    "en": "No code blocks in the latest reply",
    "ja": "直近の回答にコードブロックがありません",
    "ko": "최근 응답에 코드 블록이 없습니다",
    "es": "No hay bloques de código en la última respuesta",
    "fr": "Aucun bloc de code dans la dernière réponse",
    "de": "Kein Codeblock in der letzten Antwort"
  },
  "最近一条回复中没有代码块。": {
    "en": "No code blocks in the latest reply.",
    "ja": "直近の回答にコードブロックがありません。",
    "ko": "최근 응답에 코드 블록이 없습니다.",
    "es": "No hay bloques de código en la última respuesta.",
    "fr": "Aucun bloc de code dans la dernière réponse.",
    "de": "Kein Codeblock in der letzten Antwort."
  },
  "最近一轮为交互选择卡片（无正文可复制），请先完成选择": {
    "en": "Latest turn is an interactive choice card (no reply body to copy); complete your selection first",
    "ja": "直近ターンは対話選択カードです（コピー可能な本文なし）。先に選択を完了してください",
    "ko": "최근 턴은 대화형 선택 카드입니다(복사할 본문 없음). 먼저 선택을 완료하세요",
    "es": "El último turno es una tarjeta interactiva (sin texto para copiar); completa la elección primero",
    "fr": "Le dernier tour est une carte interactive (aucun texte à copier) ; faites un choix d'abord",
    "de": "Letzte Runde ist eine Auswahlkarte (kein Text zum Kopieren); bitte zuerst auswählen"
  },
  "服务端弹出了 151 选择题问卷。请调用 agx_task_reply(task_id=..., questionnaire_answers=[...]) 提交答案继续。": {
    "en": "The server returned a 151 multiple-choice questionnaire. Call `agx_task_reply(task_id=..., questionnaire_answers=[...])` to submit answers and continue.",
    "ja": "サーバーが 151 選択アンケートを返しました。`agx_task_reply(task_id=..., questionnaire_answers=[...])` で回答を送信して続行してください。",
    "ko": "서버에서 151 객관식 설문을 반환했습니다. `agx_task_reply(task_id=..., questionnaire_answers=[...])`를 호출해 답변을 제출하고 계속하세요.",
    "es": "El servidor devolvió un cuestionario 151. Llama a `agx_task_reply(task_id=..., questionnaire_answers=[...])` para responder y continuar.",
    "fr": "Le serveur a renvoyé un questionnaire 151. Appelez `agx_task_reply(task_id=..., questionnaire_answers=[...])` pour répondre.",
    "de": "Der Server hat einen 151-Fragebogen gesendet. Antworten Sie per `agx_task_reply(task_id=..., questionnaire_answers=[...])`."
  },
  "服务端错误:": {
    "en": "Server error:",
    "ja": "サーバーエラー:",
    "ko": "서버 오류:",
    "es": "Error del servidor:",
    "fr": "Erreur serveur :",
    "de": "Serverfehler:"
  },
  "未匹配到会话。": {
    "en": "No matching conversations.",
    "ja": "一致するセッションがありません。",
    "ko": "일치하는 세션이 없습니다.",
    "es": "No se encontraron sesiones coincidentes.",
    "fr": "Aucune conversation correspondante.",
    "de": "Keine passenden Sitzungen gefunden."
  },
  "  未匹配到会话。": {
    "en": "  No matching conversations.",
    "ja": "  一致するセッションがありません。",
    "ko": "  일치하는 세션이 없습니다.",
    "es": "  No se encontraron sesiones coincidentes.",
    "fr": "  Aucune conversation correspondante.",
    "de": "  Keine passenden Sitzungen gefunden."
  },
  "未匹配到历史会话（按 Esc 清空过滤词，或改换关键词）": {
    "en": "No matching conversations (press Esc to clear filter or try another keyword)",
    "ja": "一致する履歴がありません（Esc でフィルタ解除、または別の検索語を入力）",
    "ko": "일치하는 대화 기록이 없습니다 (Esc로 필터 초기화 또는 다른 키워드 입력)",
    "es": "No hay sesiones coincidentes (pulsa Esc para limpiar el filtro o prueba otra palabra)",
    "fr": "Aucune session trouvée (Échap pour effacer le filtre ou essayez un autre mot-clé)",
    "de": "Keine passenden Sitzungen (Esc zum Zurücksetzen des Filters oder anderen Begriff eingeben)"
  },
  "未匹配到有效操作按钮，已取消。": {
    "en": "No matching action button; cancelled.",
    "ja": "有効な操作ボタンに一致しなかったためキャンセルしました。",
    "ko": "일치하는 작업 버튼이 없어 취소되었습니다.",
    "es": "No coincide ningún botón válido; cancelado.",
    "fr": "Aucun bouton valide correspondant ; annulé.",
    "de": "Kein gültiger Aktionsbutton; abgebrochen."
  },
  "未发现后台网关 PID 记录（若在前台或 TUI 中运行，请按 Ctrl+C 或输入 /gw stop）。": {
    "en": "No background gateway PID file found (if running in foreground or TUI, press Ctrl+C or run `/gw stop`).",
    "ja": "バックグラウンドゲートウェイの PID 記録が見つかりません（フォアグラウンドや TUI 実行中は Ctrl+C または `/gw stop` を使用）。",
    "ko": "백그라운드 게이트웨이 PID 기록이 없습니다 (포그라운드 또는 TUI 실행 중이면 Ctrl+C 또는 `/gw stop`을 사용하세요).",
    "es": "No se encontró PID de pasarela en segundo plano (en primer plano o TUI usa Ctrl+C o `/gw stop`).",
    "fr": "Aucun fichier PID de passerelle trouvé (en premier plan ou TUI, utilisez Ctrl+C ou `/gw stop`).",
    "de": "Keine Hintergrund-Gateway-PID gefunden (im Vordergrund oder TUI mit Ctrl+C oder `/gw stop` beenden)."
  },
  "未启动": {
    "en": "stopped",
    "ja": "未起動",
    "ko": "미실행",
    "es": "detenido",
    "fr": "arrêté",
    "de": "gestoppt"
  },
  "未启动（输入 /gw start 或按 Ctrl+G）": {
    "en": "stopped (type `/gw start` or press Ctrl+G)",
    "ja": "未起動（`/gw start` または Ctrl+G）",
    "ko": "미실행 (`/gw start` 입력 또는 Ctrl+G)",
    "es": "detenida (escribe `/gw start` o pulsa Ctrl+G)",
    "fr": "arrêtée (tapez `/gw start` ou Ctrl+G)",
    "de": "gestoppt (`/gw start` oder Ctrl+G)"
  },
  "未在 PATH 中找到 `agy` (Antigravity CLI)。": {
    "en": "`agy` (Antigravity CLI) not found in PATH.",
    "ja": "PATH 内に `agy` (Antigravity CLI) が見つかりません。",
    "ko": "PATH에서 `agy` (Antigravity CLI)를 찾을 수 없습니다.",
    "es": "No se encontró `agy` (Antigravity CLI) en PATH.",
    "fr": "`agy` (Antigravity CLI) introuvable dans le PATH.",
    "de": "`agy` (Antigravity CLI) wurde nicht im PATH gefunden."
  },
  "未在 PATH 中找到 `claude` (Claude Code CLI)。": {
    "en": "`claude` (Claude Code CLI) not found in PATH.",
    "ja": "PATH 内に `claude` (Claude Code CLI) が見つかりません。",
    "ko": "PATH에서 `claude` (Claude Code CLI)를 찾을 수 없습니다.",
    "es": "No se encontró `claude` (Claude Code CLI) en PATH.",
    "fr": "`claude` (Claude Code CLI) introuvable dans le PATH.",
    "de": "`claude` (Claude Code CLI) wurde nicht im PATH gefunden."
  },
  "未在 PATH 中找到 `codex` (OpenAI Codex CLI)。": {
    "en": "`codex` (OpenAI Codex CLI) not found in PATH.",
    "ja": "PATH 内に `codex` (OpenAI Codex CLI) が見つかりません。",
    "ko": "PATH에서 `codex` (OpenAI Codex CLI)를 찾을 수 없습니다.",
    "es": "No se encontró `codex` (OpenAI Codex CLI) en PATH.",
    "fr": "`codex` (OpenAI Codex CLI) introuvable dans le PATH.",
    "de": "`codex` (OpenAI Codex CLI) wurde nicht im PATH gefunden."
  },
  "未在 PATH 中找到 `opencode`。": {
    "en": "`opencode` not found in PATH.",
    "ja": "PATH 内に `opencode` が見つかりません。",
    "ko": "PATH에서 `opencode`를 찾을 수 없습니다.",
    "es": "No se encontró `opencode` en PATH.",
    "fr": "`opencode` introuvable dans le PATH.",
    "de": "`opencode` wurde nicht im PATH gefunden."
  },
  "未在 PATH 中检测到 `agy` CLI。": {
    "en": "`agy` CLI not detected in PATH.",
    "ja": "PATH 内に `agy` CLI が検出されませんでした。",
    "ko": "PATH에서 `agy` CLI가 감지되지 않았습니다.",
    "es": "No se detectó `agy` CLI en PATH.",
    "fr": "CLI `agy` non détecté dans le PATH.",
    "de": "`agy` CLI wurde nicht im PATH erkannt."
  },
  "未在 PATH 中检测到 `agy` CLI；插件包已生成至": {
    "en": "`agy` CLI not detected in PATH; plugin bundle generated at"
  },
  "未安装": {
    "en": "not installed",
    "ja": "未導入",
    "ko": "미설치",
    "es": "no instalado",
    "fr": "non installé",
    "de": "nicht installiert"
  },
  "未开通(自动回退 /app 标准对话)": {
    "en": "not enabled (auto-fallback to `/app` standard chat)",
    "ja": "未開通（`/app` 標準チャットへ自動フォールバック）",
    "ko": "미개통 (`/app` 표준 대화로 자동 폴백)",
    "es": "no habilitado (retroceso automático a chat estándar `/app`)",
    "fr": "non activé (repli auto vers le chat standard `/app`)",
    "de": "nicht freigeschaltet (automatischer Fallback auf `/app`-Chat)"
  },
  "未检测到": {
    "en": "not detected",
    "ja": "未検出",
    "ko": "감지되지 않음",
    "es": "no detectado",
    "fr": "non détecté",
    "de": "nicht erkannt"
  },
  "未检测到 Cookie。请运行 `agx login` 按提示复制浏览器请求，或添加 --allow-unauth 进行无登录态探活。": {
    "en": "No cookies detected. Run `agx login` to connect your browser session, or pass `--allow-unauth` to probe without login.",
    "ja": "Cookie が検出されません。`agx login` でブラウザセッションを接続するか、`--allow-unauth` を追加してください。",
    "ko": "Cookie가 감지되지 않았습니다. `agx login`을 실행해 브라우저 세션을 연결하거나 `--allow-unauth`를 추가하세요.",
    "es": "No se detectaron cookies. Ejecuta `agx login` para conectar tu navegador o añade `--allow-unauth`.",
    "fr": "Aucun cookie détecté. Exécutez `agx login` pour connecter votre navigateur ou ajoutez `--allow-unauth`.",
    "de": "Keine Cookies erkannt. Führen Sie `agx login` aus oder fügen Sie `--allow-unauth` hinzu."
  },
  "未登录": {
    "en": "not logged in",
    "ja": "未ログイン",
    "ko": "미로그인",
    "es": "sin sesión",
    "fr": "non connecté",
    "de": "nicht angemeldet"
  },
  "未登录 (仅探活模式)": {
    "en": "not logged in (probe-only mode)",
    "ja": "未ログイン（疎通確認モード）",
    "ko": "미로그인 (탐색 전용 모드)",
    "es": "sin sesión (modo sondeo)",
    "fr": "non connecté (mode test)",
    "de": "nicht angemeldet (Testmodus)"
  },
  "未知错误": {
    "en": "Unknown error",
    "ja": "不明なエラー",
    "ko": "알 수 없는 오류",
    "es": "Error desconocido",
    "fr": "Erreur inconnue",
    "de": "Unbekannter Fehler"
  },
  "未能从 /agent 页面提取 window.WIZ_global_data（可能被重定向到了登录页或风控页）": {
    "en": "Failed to extract `window.WIZ_global_data` from `/agent` (possibly redirected to login or challenge page)"
  },
  "未运行": {
    "en": "stopped",
    "ja": "停止中",
    "ko": "중지됨",
    "es": "detenido",
    "fr": "arrêté",
    "de": "gestoppt"
  },
  "末轮存在待处理的选择卡片，可直接用 ↑/↓ + Enter 选择": {
    "en": "Pending interactive card on latest turn; use ↑/↓ + Enter to select",
    "ja": "直近ターンに未回答の選択カードがあります。↑/↓ + Enter で選択できます",
    "ko": "최근 턴에 대기 중인 선택 카드가 있습니다. ↑/↓ + Enter로 선택하세요",
    "es": "Tarjeta interactiva pendiente en el último turno; usa ↑/↓ + Enter",
    "fr": "Carte interactive en attente ; utilisez ↑/↓ + Entrée pour choisir",
    "de": "Ausstehende Auswahlkarte; mit ↑/↓ + Enter auswählen"
  },
  "末轮附带推荐选项，按 Ctrl+P 或 /pick 快速选择": {
    "en": "Follow-up suggestions available; press Ctrl+P or `/pick` to choose",
    "ja": "推奨オプションがあります。Ctrl+P または `/pick` で選択できます",
    "ko": "추천 옵션이 있습니다. Ctrl+P 또는 `/pick`으로 빠르게 선택하세요",
    "es": "Opciones sugeridas disponibles; pulsa Ctrl+P o `/pick`",
    "fr": "Suggestions disponibles ; appuyez sur Ctrl+P ou `/pick`",
    "de": "Folgeoptionen verfügbar; Ctrl+P drücken oder `/pick` eingeben"
  },
  "本地 Chrome 会话未处于有效登录态，自动回退至剪贴板 Copy as cURL 模式...": {
    "en": "Local Chrome session is not logged into Gemini; falling back to clipboard Copy as cURL mode...",
    "ja": "ローカル Chrome セッションが有効なログイン状態ではないため、クリップボード Copy as cURL モードにフォールバックします...",
    "ko": "로컬 Chrome 세션이 유효한 로그인 상태가 아니어서 클립보드 Copy as cURL 모드로 전환합니다...",
    "es": "La sesión local de Chrome no está activa; cambiando al modo portapapeles Copy as cURL...",
    "fr": "Session Chrome locale inactive ; basculement vers la capture presse-papiers Copy as cURL...",
    "de": "Lokale Chrome-Sitzung nicht angemeldet; Wechsel zum Zwischenablage-Modus (Copy as cURL)..."
  },
  "本地 Chromium 系": {
    "en": "local Chromium-family ",
    "ja": "ローカル Chromium 系",
    "ko": "로컬 Chromium 계열 ",
    "es": "Chromium local ",
    "fr": "Chromium local ",
    "de": "lokalen Chromium-"
  },
  "本地尚无保存的历史会话坐标。": {
    "en": "No saved conversation coordinates locally.",
    "ja": "ローカルに保存されたセッション座標がありません。",
    "ko": "로컬에 저장된 이전 세션 좌표가 없습니다.",
    "es": "No hay coordenadas de sesión guardadas localmente.",
    "fr": "Aucune coordonnée de session enregistrée localement.",
    "de": "Keine lokal gespeicherten Sitzungskoordinaten vorhanden."
  },
  "本地尚无历史会话记录，已自动开启新会话": {
    "en": "No local session history; started a new session",
    "ja": "ローカル履歴がないため新規セッションを開始しました",
    "ko": "로컬 기록이 없어 새 세션을 시작했습니다",
    "es": "Sin historial local; nueva sesión iniciada",
    "fr": "Aucun historique local ; nouvelle session démarrée",
    "de": "Kein lokaler Verlauf; neue Sitzung gestartet"
  },
  "本地已安装的 Chromium 系": {
    "en": "installed local Chromium-family ",
    "ja": "インストール済みの Chromium 系",
    "ko": "설치된 로컬 Chromium 계열 ",
    "es": "Chromium instalado ",
    "fr": "Chromium installé ",
    "de": "installierten Chromium-"
  },
  "本次交互尚无对话记录。": {
    "en": "No turns recorded in this session yet.",
    "ja": "このセッションにはまだ会話記録がありません。",
    "ko": "이번 세션에 아직 대화 기록이 없습니다.",
    "es": "Aún no hay turnos en esta sesión.",
    "fr": "Aucun échange dans cette session pour l'instant.",
    "de": "Noch keine Runden in dieser Sitzung."
  },
  "本次交互记录": {
    "en": "Current Session History",
    "ja": "今回のセッション履歴",
    "ko": "이번 세션 대화 기록",
    "es": "Historial de esta sesión",
    "fr": "Historique de la session",
    "de": "Verlauf dieser Sitzung"
  },
  "查看 Vertex 网关状态与 Base URL": {
    "en": "View Vertex gateway status & Base URL",
    "ja": "Vertex ゲートウェイの状態と Base URL を表示",
    "ko": "Vertex 게이트웨이 상태 및 Base URL 확인",
    "es": "Ver estado y Base URL de la pasarela Vertex",
    "fr": "Voir l'état et la Base URL de la passerelle Vertex",
    "de": "Vertex-Gateway-Status und Base URL anzeigen"
  },
  "查看/生成 Vertex AI 网关配置、API Key 与调用代码": {
    "en": "View/generate Vertex AI gateway config, API keys, and code snippets",
    "ja": "Vertex AI ゲートウェイ設定・API キー・呼び出しコードの表示・生成",
    "ko": "Vertex AI 게이트웨이 설정, API Key 및 호출 예제 조회/생성",
    "es": "Ver/generar configuración, claves API y ejemplos de pasarela Vertex AI",
    "fr": "Voir/générer la config passerelle Vertex AI, clés API et exemples de code",
    "de": "Vertex-AI-Gateway-Konfiguration, API-Keys und Codebeispiele anzeigen/erzeugen"
  },
  "查看、切换或导出终端/TUI/MCP 多语言界面语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)": {
    "en": "View, switch, or export CLI/TUI/MCP UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "CLI/TUI/MCP の表示言語を確認・切替・エクスポート (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ko": "CLI/TUI/MCP 다국어 인터페이스 언어 확인, 전환 또는 내보내기 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "Ver, cambiar o exportar idioma de interfaz CLI/TUI/MCP (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "Afficher, changer ou exporter la langue CLI/TUI/MCP (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "CLI/TUI/MCP-Oberflächensprache anzeigen, wechseln oder exportieren (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "查看、生成或轮换 Vertex AI 网关 API Key": {
    "en": "View, create, or rotate Vertex AI gateway API keys",
    "ja": "Vertex AI ゲートウェイ API キーの表示・作成・ローテーション",
    "ko": "Vertex AI 게이트웨이 API Key 조회, 생성 또는 교체",
    "es": "Ver, generar o rotar claves API de la pasarela Vertex AI",
    "fr": "Afficher, créer ou renouveler la clé API de la passerelle Vertex AI",
    "de": "Vertex-AI-Gateway-API-Key anzeigen, erstellen oder rotieren"
  },
  "查看、生成或轮换 Vertex API Key": {
    "en": "View, create, or rotate Vertex API keys",
    "ja": "Vertex API キーの表示・作成・ローテーション",
    "ko": "Vertex API Key 조회, 생성 또는 교체",
    "es": "Ver, generar o rotar claves API Vertex",
    "fr": "Afficher, créer ou renouveler la clé API Vertex",
    "de": "Vertex-API-Key anzeigen, erstellen oder rotieren"
  },
  "查看交互命令与快捷键帮助": {
    "en": "Show interactive commands and shortcuts help",
    "ja": "対話コマンドとショートカットのヘルプを表示",
    "ko": "대화형 명령 및 단축키 도움말 보기",
    "es": "Ver ayuda de comandos interactivos y atajos",
    "fr": "Afficher l'aide des commandes et raccourcis",
    "de": "Hilfe zu interaktiven Befehlen & Kürzeln anzeigen"
  },
  "查看全屏 TUI 命令与快捷键说明": {
    "en": "Show full-screen TUI commands and keyboard shortcuts",
    "ja": "フルスクリーン TUI のコマンドとショートカット説明を表示",
    "ko": "풀스크린 TUI 명령어 및 단축키 안내 보기",
    "es": "Ver comandos y atajos de teclado de la TUI",
    "fr": "Afficher les commandes et raccourcis du TUI plein écran",
    "de": "Vollbild-TUI-Befehle und Tastenkürzel anzeigen"
  },
  "查看可用模型 / 当前状态 / 远端会话列表": {
    "en": "View available models / current status / remote sessions",
    "ja": "利用可能モデル / 現在の状態 / リモートセッション一覧を表示",
    "ko": "사용 가능 모델 / 현재 상태 / 원격 세션 목록 보기",
    "es": "Ver modelos disponibles / estado actual / sesiones remotas",
    "fr": "Voir modèles disponibles / état actuel / sessions distantes",
    "de": "Verfügbare Modelle / aktuellen Status / Remote-Sitzungen anzeigen"
  },
  "查看当前交互状态与会话信息": {
    "en": "View current interactive status and session info",
    "ja": "現在の対話状態とセッション情報を表示",
    "ko": "현재 대화 상태 및 세션 정보 보기",
    "es": "Ver estado interactivo e información de sesión",
    "fr": "Voir l'état interactif et les infos de session",
    "de": "Aktuellen Sitzungsstatus und Informationen anzeigen"
  },
  "查看当前登录状态、默认配置与最近会话坐标": {
    "en": "View current login status, defaults, and latest session coordinates",
    "ja": "現在のログイン状態、既定設定、直近セッション座標を表示",
    "ko": "현재 로그인 상태, 기본 설정 및 최근 세션 좌표 확인",
    "es": "Ver estado de sesión, valores predeterminados y coordenadas recientes",
    "fr": "Voir l'état de connexion, la config par défaut et la dernière session",
    "de": "Anmeldestatus, Standardwerte und letzte Sitzungskoordinaten anzeigen"
  },
  "查看当前账号可用模型、默认配置与全部模型/effort 参数表": {
    "en": "View available models on your account, defaults, and full model/effort matrix",
    "ja": "アカウントの利用可能モデル、既定設定、全モデル/effort 一覧を表示",
    "ko": "현재 계정의 사용 가능 모델, 기본 설정 및 전체 모델/effort 표 확인",
    "es": "Ver modelos disponibles en la cuenta, ajustes por defecto y tabla de modelos/effort",
    "fr": "Voir les modèles disponibles du compte, valeurs par défaut et table modèles/effort",
    "de": "Verfügbare Kontomodelle, Standardwerte und vollständige Modell-/Effort-Tabelle anzeigen"
  },
  "查看或修改流式空闲超时秒数（默认 600，持续收到思考或正文期间自动续期）": {
    "en": "View or update stream idle timeout in seconds (default: 600; auto-renews during active thoughts/text)",
    "ja": "ストリーム無通信タイムアウト秒数の表示・変更（既定: 600、思考・本文受信中は自動延長）",
    "ko": "스트리밍 유휴 타임아웃(초) 확인 또는 수정 (기본 600, 사고/본문 수신 중 자동 연장)",
    "es": "Ver o cambiar el tiempo de inactividad del stream en segundos (por defecto 600; autorrenovable)",
    "fr": "Voir ou modifier le délai d'inactivité du flux en secondes (défaut : 600 ; renouvelé en activité)",
    "de": "Stream-Idle-Timeout in Sekunden anzeigen/ändern (Standard: 600; verlängert sich bei Aktivität)"
  },
  "查看或修改账号自适应、浏览器/多账号、代理、模型档位映射与端口配置 (~/.config/agx/config.json)": {
    "en": "View or modify adaptive account settings, browser/multi-account, proxy, model tier mapping, and ports (`~/.config/agx/config.json`)",
    "ja": "アカウント自動適応・ブラウザ/複数アカウント・プロキシ・モデルティア・ポート設定の表示/変更 (`~/.config/agx/config.json`)",
    "ko": "계정 자동 적응, 브라우저/다중 계정, 프록시, 모델 등급 매핑 및 포트 설정 조회/수정 (`~/.config/agx/config.json`)",
    "es": "Ver o editar ajustes adaptativos de cuenta, navegador/multicuenta, proxy, mapeo de modelos y puertos (`~/.config/agx/config.json`)",
    "fr": "Voir ou modifier l'adaptation compte, navigateur/multicompte, proxy, mapping modèles et ports (`~/.config/agx/config.json`)",
    "de": "Kontoanpassung, Browser/Multikonto, Proxy, Modellstufen und Ports anzeigen/ändern (`~/.config/agx/config.json`)"
  },
  "查看或切换 Tailscale Funnel 对该隐藏 MCP 路径的受控公网映射": {
    "en": "View or toggle Tailscale Funnel public HTTPS mapping for the secret MCP path",
    "ja": "隠し MCP パスに対する Tailscale Funnel 制御公開マッピングを確認・切替",
    "ko": "비밀 MCP 경로에 대한 Tailscale Funnel 공인 매핑 확인 또는 전환",
    "es": "Ver o alternar el mapeo público Tailscale Funnel para la ruta MCP oculta",
    "fr": "Voir ou basculer l'exposition Tailscale Funnel du sous-chemin MCP secret",
    "de": "Tailscale-Funnel-Freigabe für den geheimen MCP-Unterpfad anzeigen oder umschalten"
  },
  "查看或切换思考强度（auto/low/medium/high/max）": {
    "en": "View or switch thinking effort (auto/low/medium/high/max)",
    "ja": "思考強度を表示・切り替え（auto/low/medium/high/max）",
    "ko": "사고 강도 확인 또는 전환 (auto/low/medium/high/max)",
    "es": "Ver o cambiar intensidad de pensamiento (auto/low/medium/high/max)",
    "fr": "Voir ou changer l'intensité de réflexion (auto/low/medium/high/max)",
    "de": "Denkintensität anzeigen oder wechseln (auto/low/medium/high/max)"
  },
  "查看或切换模型（如 /model carbon）": {
    "en": "View or switch model (e.g. `/model carbon`)",
    "ja": "モデルを表示・切り替え（例: `/model carbon`）",
    "ko": "모델 확인 또는 전환 (예: `/model carbon`)",
    "es": "Ver o cambiar modelo (ej. `/model carbon`)",
    "fr": "Voir ou changer de modèle (ex. `/model carbon`)",
    "de": "Modell anzeigen oder wechseln (z. B. `/model carbon`)"
  },
  "查看或热切思考强度（auto/low/medium/high/max）": {
    "en": "View or hot-switch thinking effort (auto/low/medium/high/max)",
    "ja": "思考強度を表示・即時切替（auto/low/medium/high/max）",
    "ko": "사고 강도 확인 또는 즉시 전환 (auto/low/medium/high/max)",
    "es": "Ver o cambiar en caliente la intensidad de pensamiento (auto/low/medium/high/max)",
    "fr": "Voir ou changer à chaud l'intensité de réflexion (auto/low/medium/high/max)",
    "de": "Denkintensität anzeigen oder im Betrieb wechseln (auto/low/medium/high/max)"
  },
  "查看或热切模型（如 /m carbon、/m neon、/m hydrogen）": {
    "en": "View or hot-switch model (e.g. `/m carbon`, `/m neon`, `/m hydrogen`)",
    "ja": "モデルを表示・即時切替（例: `/m carbon`・`/m neon`・`/m hydrogen`）",
    "ko": "모델 확인 또는 즉시 전환 (예: `/m carbon`, `/m neon`, `/m hydrogen`)",
    "es": "Ver o cambiar modelo en caliente (ej. `/m carbon`, `/m neon`, `/m hydrogen`)",
    "fr": "Voir ou changer de modèle à chaud (ex. `/m carbon`, `/m neon`, `/m hydrogen`)",
    "de": "Modell anzeigen oder wechseln (z. B. `/m carbon`, `/m neon`, `/m hydrogen`)"
  },
  "查看或热切模型（如 /model carbon / neon / hydrogen）": {
    "en": "View or hot-switch model (e.g. `/model carbon / neon / hydrogen`)",
    "ja": "モデルを表示・即時切替（例: `/model carbon / neon / hydrogen`）",
    "ko": "모델 확인 또는 즉시 전환 (예: `/model carbon / neon / hydrogen`)",
    "es": "Ver o cambiar modelo en caliente (ej. `/model carbon / neon / hydrogen`)",
    "fr": "Voir ou changer de modèle à chaud (ex. `/model carbon / neon / hydrogen`)",
    "de": "Modell anzeigen oder wechseln (z. B. `/model carbon / neon / hydrogen`)"
  },
  "查看或生成 Vertex AI 网关 API Key": {
    "en": "View or generate Vertex AI gateway API key",
    "ja": "Vertex AI ゲートウェイ API キーを表示・生成",
    "ko": "Vertex AI 게이트웨이 API Key 확인 또는 생성",
    "es": "Ver o generar clave API de pasarela Vertex AI",
    "fr": "Voir ou créer une clé API de passerelle Vertex AI",
    "de": "Vertex-AI-Gateway-API-Key anzeigen oder erzeugen"
  },
  "查看最近的脱敏远程安全审计日志": {
    "en": "View recent redacted remote security audit logs",
    "ja": "直近のマスク済みリモートセキュリティ監査ログを表示",
    "ko": "최근 마스킹된 원격 보안 감사 로그 확인",
    "es": "Ver registros recientes de auditoría de seguridad remota",
    "fr": "Consulter les journaux récents d'audit de sécurité distante",
    "de": "Aktuelle maskierte Remote-Sicherheits-Audit-Logs anzeigen"
  },
  "查看本次 TUI 提问历史": {
    "en": "View prompt history in this TUI session",
    "ja": "今回の TUI セッションの質問履歴を表示",
    "ko": "이번 TUI 세션의 질문 기록 보기",
    "es": "Ver historial de preguntas de esta sesión TUI",
    "fr": "Voir l'historique des questions de cette session TUI",
    "de": "Frageverlauf dieser TUI-Sitzung anzeigen"
  },
  "查看本轮交互提问历史": {
    "en": "View prompt history in this interactive session",
    "ja": "今回の対話セッションの質問履歴を表示",
    "ko": "이번 대화 세션의 질문 기록 보기",
    "es": "Ver historial de preguntas de esta sesión",
    "fr": "Voir l'historique des questions de la session",
    "de": "Frageverlauf dieser Sitzung anzeigen"
  },
  "查看本轮历史 / 刷新登录同步 / 清屏": {
    "en": "View turn history / re-sync login / clear screen",
    "ja": "履歴表示 / ログイン再同期 / 画面クリア",
    "ko": "대화 기록 보기 / 로그인 동기화 갱신 / 화면 지우기",
    "es": "Ver historial / resincronizar sesión / limpiar pantalla",
    "fr": "Historique / resynchroniser connexion / effacer l'écran",
    "de": "Verlauf anzeigen / Login neu synchronisieren / Bildschirm leeren"
  },
  "查看网关状态与 Base URL": {
    "en": "View gateway status and Base URL",
    "ja": "ゲートウェイ状態と Base URL を表示",
    "ko": "게이트웨이 상태 및 Base URL 확인",
    "es": "Ver estado de la pasarela y Base URL",
    "fr": "Voir l'état de la passerelle et la Base URL",
    "de": "Gateway-Status und Base URL anzeigen"
  },
  "查看网关运行状态、Base URL 与 Key 概要": {
    "en": "View gateway status, Base URLs, and API key summary",
    "ja": "ゲートウェイの稼働状態・Base URL・キー概要を表示",
    "ko": "게이트웨이 실행 상태, Base URL 및 키 요약 확인",
    "es": "Ver estado de ejecución, Base URL y resumen de claves de la pasarela",
    "fr": "Voir l'état de la passerelle, les Base URL et le résumé des clés",
    "de": "Gateway-Laufzeitstatus, Base-URLs und Key-Übersicht anzeigen"
  },
  "查看网关运行状态、安全策略、拦截统计与 Tailscale Funnel 接入命令": {
    "en": "View gateway status, security policies, block stats, and Tailscale Funnel setup commands",
    "ja": "ゲートウェイ稼働状態・セキュリティポリシー・遮断統計・Tailscale Funnel コマンドを表示",
    "ko": "게이트웨이 실행 상태, 보안 정책, 차단 통계 및 Tailscale Funnel 연결 명령 확인",
    "es": "Ver estado de pasarela, políticas de seguridad, bloqueos y comandos Tailscale Funnel",
    "fr": "Voir l'état de la passerelle, règles de sécurité, blocages et commandes Tailscale Funnel",
    "de": "Gateway-Status, Sicherheitsrichtlinien, Blockierstatistik und Tailscale-Funnel-Befehle anzeigen"
  },
  "查看账号、会话与网关综合状态": {
    "en": "View combined account, session, and gateway status",
    "ja": "アカウント・セッション・ゲートウェイの総合状態を表示",
    "ko": "계정, 세션 및 게이트웨이 종합 상태 확인",
    "es": "Ver estado combinado de cuenta, sesión y pasarela",
    "fr": "Voir l'état global du compte, de la session et de la passerelle",
    "de": "Gesamtstatus von Konto, Sitzung und Gateway anzeigen"
  },
  "标记为 Agent Direct Message": {
    "en": "Mark as Agent Direct Message"
  },
  "核心动态参数": {
    "en": "Core Dynamic Parameters",
    "ja": "コア動的パラメータ",
    "ko": "핵심 동적 매개변수",
    "es": "Parámetros dinámicos principales",
    "fr": "Paramètres dynamiques clés",
    "de": "Dynamische Kernparameter"
  },
  "检测到交互选择卡片，请用 ↑/↓ 与 Enter 完成选择（Esc 收起）": {
    "en": "Interactive choice card detected; use ↑/↓ and Enter to select (Esc to dismiss)",
    "ja": "対話選択カードを検出しました。↑/↓ と Enter で選択してください（Esc で閉じる）",
    "ko": "대화형 선택 카드가 감지되었습니다. ↑/↓ 및 Enter로 선택하세요 (Esc로 닫기)",
    "es": "Tarjeta interactiva detectada; usa ↑/↓ y Enter para elegir (Esc para cerrar)",
    "fr": "Carte interactive détectée ; utilisez ↑/↓ et Entrée pour choisir (Échap pour fermer)",
    "de": "Interaktive Auswahlkarte erkannt; mit ↑/↓ und Enter wählen (Esc zum Schließen)"
  },
  "检测到旧 Cookie 已轮换，已自动从本机 Chrome 刷新登录态。": {
    "en": "Rotated cookies detected; automatically refreshed login session from local Chrome.",
    "ja": "古い Cookie のローテーションを検出し、ローカル Chrome からログイン状態を自動更新しました。",
    "ko": "이전 Cookie 교체가 감지되어 로컬 Chrome에서 로그인 세션을 자동 갱신했습니다.",
    "es": "Se detectó rotación de cookies; sesión actualizada automáticamente desde Chrome local.",
    "fr": "Rotation de cookies détectée ; session actualisée automatiquement depuis Chrome local.",
    "de": "Rotierte Cookies erkannt; Anmeldung automatisch aus lokalem Chrome aktualisiert."
  },
  "检测到浏览器 Copy as fetch 代码，Chrome 的 Copy as fetch 默认不包含 Cookie（只有 credentials: include）。请改选 Copy -> Copy as cURL 或 Copy as fetch (Node.js)。": {
    "en": "Detected browser `Copy as fetch` snippet; Chrome's `Copy as fetch` omits cookies (`credentials: include` only). Choose `Copy -> Copy as cURL` or `Copy as fetch (Node.js)` instead.",
    "ja": "ブラウザの `Copy as fetch` が検出されました。通常の `Copy as fetch` には Cookie が含まれないため、`Copy -> Copy as cURL` または `Copy as fetch (Node.js)` を選択してください。",
    "ko": "브라우저 `Copy as fetch` 코드가 감지되었습니다. 기본 `Copy as fetch`에는 Cookie가 포함되지 않으므로 `Copy -> Copy as cURL` 또는 `Copy as fetch (Node.js)`를 선택하세요.",
    "es": "Se detectó `Copy as fetch`, que no incluye cookies en Chrome. Elige `Copy -> Copy as cURL` o `Copy as fetch (Node.js)`.",
    "fr": "Extrait `Copy as fetch` détecté (sans cookies dans Chrome). Choisissez `Copy -> Copy as cURL` ou `Copy as fetch (Node.js)`.",
    "de": "`Copy as fetch` erkannt (enthält in Chrome keine Cookies). Bitte `Copy -> Copy as cURL` oder `Copy as fetch (Node.js)` wählen."
  },
  "模型代号(如 carbon/neon/hydrogen)、类别(auto/fast/thinking/pro/ultra)或 16 位 modeId": {
    "en": "Model alias (e.g. `carbon`/`neon`/`hydrogen`), tier (`auto`/`fast`/`thinking`/`pro`/`ultra`), or 16-hex `modeId`",
    "ja": "モデル名（例: `carbon`/`neon`/`hydrogen`）、カテゴリ（`auto`/`fast`/`thinking`/`pro`/`ultra`）、または16桁 `modeId`",
    "ko": "모델 별칭(예: `carbon`/`neon`/`hydrogen`), 등급(`auto`/`fast`/`thinking`/`pro`/`ultra`) 또는 16자리 `modeId`",
    "es": "Alias de modelo (ej. `carbon`/`neon`/`hydrogen`), categoría (`auto`/`fast`/`thinking`/`pro`/`ultra`) o `modeId` de 16 hex",
    "fr": "Alias de modèle (ex. `carbon`/`neon`/`hydrogen`), catégorie (`auto`/`fast`/`thinking`/`pro`/`ultra`) ou `modeId` 16 hex",
    "de": "Modell-Alias (z. B. `carbon`/`neon`/`hydrogen`), Kategorie (`auto`/`fast`/`thinking`/`pro`/`ultra`) oder 16-Hex-`modeId`"
  },
  "模型切换": {
    "en": "Switch Model",
    "ja": "モデル切替",
    "ko": "모델 전환",
    "es": "Cambiar modelo",
    "fr": "Changer de modèle",
    "de": "Modellwechsel"
  },
  "模型已切换": {
    "en": "Model Switched",
    "ja": "モデルを切り替えました",
    "ko": "모델 전환됨",
    "es": "Modelo cambiado",
    "fr": "Modèle changé",
    "de": "Modell gewechselt"
  },
  "模型输出 (最终修订):": {
    "en": "Model output (final revision):",
    "ja": "モデル出力 (最終改訂):",
    "ko": "모델 출력 (최종 수정본):",
    "es": "Salida del modelo (revisión final):",
    "fr": "Sortie du modèle (révision finale) :",
    "de": "Modellausgabe (Endfassung):"
  },
  "模型输出:": {
    "en": "Model output:",
    "ja": "モデル出力:",
    "ko": "모델 출력:",
    "es": "Salida del modelo:",
    "fr": "Sortie du modèle :",
    "de": "Modellausgabe:"
  },
  "模型默认": {
    "en": "model default",
    "ja": "モデル既定",
    "ko": "모델 기본값",
    "es": "por defecto del modelo",
    "fr": "défaut du modèle",
    "de": "Modellstandard"
  },
  "正在下方输入本题自定义回答：按 Enter 确认本题 · Esc 返回选项": {
    "en": "Typing custom answer below: press Enter to confirm · Esc back to options",
    "ja": "下欄に自由回答を入力中：Enter で確定 · Esc で選択肢に戻る",
    "ko": "아래에 직접 답변 입력 중: Enter 확인 · Esc 옵션으로 돌아가기",
    "es": "Escribiendo respuesta personalizada abajo: Enter confirmar · Esc volver",
    "fr": "Saisie de réponse libre ci-dessous : Entrée valider · Échap retour",
    "de": "Eigene Antwort unten eingeben: Enter bestätigen · Esc zurück"
  },
  "正在中断当前生成…": {
    "en": "Interrupting current generation…",
    "ja": "現在の生成を中断しています…",
    "ko": "현재 생성을 중단하는 중…",
    "es": "Interrumpiendo generación actual…",
    "fr": "Interruption de la génération en cours…",
    "de": "Aktuelle Generierung wird abgebrochen…"
  },
  "正在加载下一页网页历史会话…": {
    "en": "Loading next page of Gemini Web history…",
    "ja": "次のページの Web 履歴を読み込み中…",
    "ko": "다음 페이지 웹 대화 기록 불러오는 중…",
    "es": "Cargando siguiente página del historial web…",
    "fr": "Chargement de la page suivante de l'historique web…",
    "de": "Nächste Seite des Web-Verlaufs wird geladen…"
  },
  "正在后台刷新页面配置与实时模型…": {
    "en": "Refreshing page config and live models in background…",
    "ja": "ページ設定と利用可能モデルをバックグラウンド更新中…",
    "ko": "백그라운드에서 페이지 설정 및 실시간 모델 갱신 중…",
    "es": "Actualizando configuración y modelos en segundo plano…",
    "fr": "Actualisation de la configuration et des modèles en arrière-plan…",
    "de": "Seitenkonfiguration und Live-Modelle werden aktualisiert…"
  },
  "正在后台拉取远端会话列表…": {
    "en": "Fetching remote conversation list in background…",
    "ja": "リモートセッション一覧をバックグラウンド取得中…",
    "ko": "백그라운드에서 원격 세션 목록 가져오는 중…",
    "es": "Obteniendo sesiones remotas en segundo plano…",
    "fr": "Récupération des sessions distantes en arrière-plan…",
    "de": "Remote-Sitzungsliste wird im Hintergrund geladen…"
  },
  "正在导出当前会话为 Markdown…": {
    "en": "Exporting current conversation to Markdown…",
    "ja": "現在の会話を Markdown にエクスポート中…",
    "ko": "현재 세션을 Markdown으로 내보내는 중…",
    "es": "Exportando conversación actual a Markdown…",
    "fr": "Exportation de la session en Markdown…",
    "de": "Aktuelle Sitzung wird als Markdown exportiert…"
  },
  "正在拉取 Gemini 网页历史会话列表…": {
    "en": "Fetching Gemini Web conversation history…",
    "ja": "Gemini Web 履歴セッション一覧を取得中…",
    "ko": "Gemini 웹 대화 기록 목록 가져오는 중…",
    "es": "Obteniendo historial de sesiones de Gemini Web…",
    "fr": "Récupération de l'historique Gemini Web…",
    "de": "Gemini-Web-Sitzungsverlauf wird abgerufen…"
  },
  "正在拉取当前账号实时可用模型 (otAQ7b)...": {
    "en": "Fetching live available models on account (otAQ7b)...",
    "ja": "アカウントの利用可能モデルを取得中 (otAQ7b)...",
    "ko": "현재 계정의 실시간 사용 가능 모델 가져오는 중 (otAQ7b)...",
    "es": "Obteniendo modelos disponibles en la cuenta (otAQ7b)...",
    "fr": "Récupération des modèles disponibles du compte (otAQ7b)...",
    "de": "Verfügbare Live-Modelle des Kontos werden geladen (otAQ7b)..."
  },
  "正常": {
    "en": "healthy",
    "ja": "正常",
    "ko": "정상",
    "es": "correcto",
    "fr": "opérationnel",
    "de": "bereit"
  },
  "每轮正文最大返回字符数": {
    "en": "Max characters returned per turn body",
    "ja": "各ターン本文の最大返却文字数",
    "ko": "턴당 본문 최대 반환 글자 수",
    "es": "Máximo de caracteres devueltos por turno",
    "fr": "Nombre max de caractères renvoyés par tour",
    "de": "Maximale Zeichenanzahl pro Antwortrunde"
  },
  "每页拉取条数": {
    "en": "Items per page",
    "ja": "1ページあたりの取得件数",
    "ko": "페이지당 가져올 항목 수",
    "es": "Elementos por página",
    "fr": "Éléments par page",
    "de": "Einträge pro Seite"
  },
  "沿用上次缓存的会话继续对话": {
    "en": "Continue from the last cached conversation",
    "ja": "前回キャッシュしたセッションを引き継いで会話",
    "ko": "마지막으로 캐시된 세션을 이어서 대화",
    "es": "Continuar desde la última sesión en caché",
    "fr": "Reprendre la dernière session mise en cache",
    "de": "Letzte zwischengespeicherte Sitzung fortsetzen"
  },
  "活跃 MCP 会话数已达安全上限。": {
    "en": "Active MCP session count has reached the safety limit."
  },
  "流式空闲超时设置": {
    "en": "Stream Idle Timeout",
    "ja": "ストリーム無通信タイムアウト設定",
    "ko": "스트리밍 유휴 타임아웃 설정",
    "es": "Tiempo de espera de inactividad del stream",
    "fr": "Délai d'inactivité du flux",
    "de": "Stream-Idle-Timeout"
  },
  "流式连接": {
    "en": "Stream connection",
    "ja": "ストリーム接続",
    "ko": "스트리밍 연결",
    "es": "Conexión de streaming",
    "fr": "Connexion de flux",
    "de": "Stream-Verbindung"
  },
  "清屏并重绘欢迎卡片": {
    "en": "Clear screen and redraw welcome banner",
    "ja": "画面をクリアしてウェルカムカードを再描画",
    "ko": "화면을 지우고 환영 배너 다시 그리기",
    "es": "Limpiar pantalla y redibujar bienvenida",
    "fr": "Effacer l'écran et réafficher l'accueil",
    "de": "Bildschirm leeren und Willkommenskarte neu zeichnen"
  },
  "清空会话坐标，开启全新对话": {
    "en": "Reset session coordinates and start a fresh chat",
    "ja": "セッション座標をクリアして新しい会話を開始",
    "ko": "세션 좌표를 초기화하고 새 대화 시작",
    "es": "Limpiar coordenadas e iniciar nueva conversación",
    "fr": "Réinitialiser la session et démarrer un nouveau chat",
    "de": "Sitzungskoordinaten leeren und neuen Chat starten"
  },
  "清空视口并保留当前会话上下文": {
    "en": "Clear viewport while keeping current conversation context",
    "ja": "現在の会話文脈を保持したまま画面表示をクリア",
    "ko": "현재 대화 컨텍스트를 유지한 채 화면 지우기",
    "es": "Limpiar vista conservando el contexto actual",
    "fr": "Effacer l'affichage en gardant le contexte actuel",
    "de": "Ansicht leeren und aktuellen Gesprächskontext behalten"
  },
  "滚动到当前对话历史最顶部": {
    "en": "Scroll to the top of conversation history",
    "ja": "会話履歴の先頭へスクロール",
    "ko": "현재 대화 기록 맨 위로 스크롤",
    "es": "Desplazar al inicio del historial",
    "fr": "Défiler tout en haut de l'historique",
    "de": "Zum Anfang des Gesprächsverlaufs scrollen"
  },
  "滚动回当前对话最新底部并恢复自动跟随": {
    "en": "Scroll back to bottom and resume auto-follow",
    "ja": "最新の末尾へスクロールして自動追従を再開",
    "ko": "대화 맨 아래로 돌아가 자동 스크롤 복원",
    "es": "Volver al final y reactivar autoseguimiento",
    "fr": "Revenir tout en bas et réactiver le suivi auto",
    "de": "Zum Ende zurückscrollen und Auto-Follow fortsetzen"
  },
  "滚历史 ·": {
    "en": " scroll ·",
    "ja": " 履歴スクロール ·",
    "ko": " 기록 스크롤 ·",
    "es": " desplazar ·",
    "fr": " défiler ·",
    "de": " Verlauf ·"
  },
  " 滚历史 · ": {
    "en": " scroll · ",
    "ja": " 履歴スクロール · ",
    "ko": " 기록 스크롤 · ",
    "es": " desplazar · ",
    "fr": " défiler · ",
    "de": " Verlauf · "
  },
  "滚轮/↑↓": {
    "en": "Wheel/↑↓",
    "ja": "ホイール/↑↓",
    "ko": "휠/↑↓",
    "es": "Rueda/↑↓",
    "fr": "Molette/↑↓",
    "de": "Mausrad/↑↓"
  },
  "滚轮捕获:开(⌥拖选)": {
    "en": "Wheel:ON(⌥drag)",
    "ja": "ホイール捕捉:ON(⌥選択)",
    "ko": "휠캡처:켜짐(⌥드래그)",
    "es": "Rueda:ON(⌥arrastrar)",
    "fr": "Molette:ON(⌥glisser)",
    "de": "Mausrad:EIN(⌥Ziehen)"
  },
  "现在可以直接对话，例如: agx chat \"你好，介绍一下你能做什么\"": {
    "en": "Ready to chat! Try: `agx chat \"Hello, what can you help me build?\"`",
    "ja": "すぐに会話を始められます。例: `agx chat \"こんにちは、何ができるか教えて\"`",
    "ko": "이제 바로 대화할 수 있습니다. 예: `agx chat \"안녕, 무엇을 할 수 있는지 소개해 줘\"`",
    "es": "¡Listo para chatear! Ejemplo: `agx chat \"Hola, ¿qué puedes hacer?\"`",
    "fr": "Prêt à discuter ! Exemple : `agx chat \"Bonjour, que peux-tu faire ?\"`",
    "de": "Bereit zum Chatten! Beispiel: `agx chat \"Hallo, wobei kannst du helfen?\"`"
  },
  "生成 AIzaSy 风格的兼容 Key": {
    "en": "Generate AIzaSy-compatible key",
    "ja": "AIzaSy 形式の互換キーを生成",
    "ko": "AIzaSy 호환 스타일 키 생성",
    "es": "Generar clave compatible estilo AIzaSy",
    "fr": "Générer une clé compatible AIzaSy",
    "de": "AIzaSy-kompatiblen Key erzeugen"
  },
  "生成 OpenAI / Anthropic / Vertex AI 调用代码": {
    "en": "Generate OpenAI / Anthropic / Vertex AI client code snippets",
    "ja": "OpenAI / Anthropic / Vertex AI 呼び出しコード例を生成",
    "ko": "OpenAI / Anthropic / Vertex AI 호출 코드 예제 생성",
    "es": "Generar código de ejemplo OpenAI / Anthropic / Vertex AI",
    "fr": "Générer des exemples de code OpenAI / Anthropic / Vertex AI",
    "de": "OpenAI- / Anthropic- / Vertex-AI-Aufrufbeispiele generieren"
  },
  "生成与运行 Vertex AI 兼容 API 网关（Base URL、Vertex 格式与 API Key 管理）": {
    "en": "Configure and run the Vertex AI-compatible local API gateway (OpenAI / Anthropic / Vertex endpoints & API keys)",
    "ja": "Vertex AI 互換ローカル API ゲートウェイの設定・起動（OpenAI / Anthropic / Vertex & API キー管理）",
    "ko": "Vertex AI 호환 로컬 API 게이트웨이 구성 및 실행 (Base URL, 다중 프로토콜 및 API Key 관리)",
    "es": "Configurar y ejecutar la pasarela API compatible con Vertex AI (Base URL y gestión de claves API)",
    "fr": "Configurer et exécuter la passerelle API compatible Vertex AI (Base URL et gestion des clés API)",
    "de": "Vertex-AI-kompatibles lokales API-Gateway einrichten & starten (Base URL & API-Key-Verwaltung)"
  },
  "生成遥测:": {
    "en": "Telemetry:",
    "ja": "生成テレメトリ:",
    "ko": "생성 텔레메트리:",
    "es": "Telemetría:",
    "fr": "Télémétrie :",
    "de": "Telemetrie:"
  },
  "生效配置:": {
    "en": "Effective config:",
    "ja": "有効な設定:",
    "ko": "적용된 설정:",
    "es": "Config activa:",
    "fr": "Config active :",
    "de": "Aktive Konfig:"
  },
  "用户取消或未安装该浏览器": {
    "en": "User cancelled or browser not installed",
    "ja": "ユーザーによりキャンセルされたか、ブラウザが未導入です",
    "ko": "사용자가 취소했거나 해당 브라우저가 설치되어 있지 않습니다",
    "es": "Cancelado por el usuario o navegador no instalado",
    "fr": "Annulé par l'utilisateur ou navigateur non installé",
    "de": "Vom Benutzer abgebrochen oder Browser nicht installiert"
  },
  "用法: /list [条数] [all]，例如 /list 15 all": {
    "en": "Usage: `/list [count] [all]`, e.g. `/list 15 all`",
    "ja": "使い方: `/list [件数] [all]`（例: `/list 15 all`）",
    "ko": "사용법: `/list [개수] [all]`, 예: `/list 15 all`",
    "es": "Uso: `/list [cantidad] [all]`, ej. `/list 15 all`",
    "fr": "Utilisation : `/list [nombre] [all]`, ex. `/list 15 all`",
    "de": "Verwendung: `/list [Anzahl] [all]`, z. B. `/list 15 all`"
  },
  "用法: `agx config set <section.key> <value>`，例如 `agx config set network.proxy http://127.0.0.1:7890`": {
    "en": "Usage: `agx config set <section.key> <value>`, e.g. `agx config set network.proxy http://127.0.0.1:7890`",
    "ja": "使用法: `agx config set <section.key> <value>`（例: `agx config set network.proxy http://127.0.0.1:7890`）",
    "ko": "사용법: `agx config set <section.key> <value>`, 예: `agx config set network.proxy http://127.0.0.1:7890`",
    "es": "Uso: `agx config set <section.key> <value>`, ej. `agx config set network.proxy http://127.0.0.1:7890`",
    "fr": "Utilisation : `agx config set <section.key> <value>`, ex. `agx config set network.proxy http://127.0.0.1:7890`",
    "de": "Verwendung: `agx config set <section.key> <value>`, z. B. `agx config set network.proxy http://127.0.0.1:7890`"
  },
  "用法: `agx config unset <section.key>`": {
    "en": "Usage: `agx config unset <section.key>`",
    "ja": "使用法: `agx config unset <section.key>`",
    "ko": "사용법: `agx config unset <section.key>`",
    "es": "Uso: `agx config unset <section.key>`",
    "fr": "Utilisation : `agx config unset <section.key>`",
    "de": "Verwendung: `agx config unset <section.key>`"
  },
  "登录 Cookie 已过期，请退出运行一次 agx login 连接 Chrome": {
    "en": "Login cookies expired; exit and run `agx login` once to reconnect Chrome",
    "ja": "ログイン Cookie が期限切れです。終了して `agx login` を実行し Chrome に接続してください",
    "ko": "로그인 Cookie가 만료되었습니다. 종료 후 `agx login`을 실행해 Chrome을 연결하세요",
    "es": "Cookies caducadas; sal y ejecuta `agx login` para reconectar Chrome",
    "fr": "Cookies expirés ; quittez et lancez `agx login` pour reconnecter Chrome",
    "de": "Cookies abgelaufen; beenden und einmal `agx login` zur Chrome-Verbindung ausführen"
  },
  "登录态已过期": {
    "en": "Session Expired",
    "ja": "ログイン期限切れ",
    "ko": "로그인 세션 만료",
    "es": "Sesión caducada",
    "fr": "Session expirée",
    "de": "Sitzung abgelaufen"
  },
  "监听剪贴板直到捕获有效 Google Cookie/cURL": {
    "en": "Watch clipboard until valid Google Cookie/cURL is captured",
    "ja": "有効な Google Cookie/cURL を検出するまでクリップボードを監視",
    "ko": "유효한 Google Cookie/cURL이 감지될 때까지 클립보드 감시",
    "es": "Escuchar el portapapeles hasta capturar una Cookie/cURL válida de Google",
    "fr": "Surveiller le presse-papiers jusqu'à capturer un Cookie/cURL Google valide",
    "de": "Zwischenablage überwachen, bis gültige Google-Cookies/cURL erkannt werden"
  },
  "目标会话加载失败": {
    "en": "Failed to Load Target Session",
    "ja": "対象セッションの読込失敗",
    "ko": "대상 세션 불러오기 실패",
    "es": "Error al cargar la sesión destino",
    "fr": "Échec du chargement de la session cible",
    "de": "Zielsitzung konnte nicht geladen werden"
  },
  "目标客户端（默认 all 输出全部配置指南）": {
    "en": "Target client (default: `all` prints setup guides for all clients)",
    "ja": "対象クライアント（既定: `all` で全クライアントの設定手順を表示）",
    "ko": "대상 클라이언트 (기본값: `all`은 전체 연결 가이드 출력)",
    "es": "Cliente destino (por defecto `all` muestra todas las guías)",
    "fr": "Client cible (défaut : `all` affiche tous les guides)",
    "de": "Ziel-Client (Standard: `all` gibt alle Einrichtungsanleitungen aus)"
  },
  "目标宿主环境（默认 all 同时安装到 Antigravity 与 Claude Code）": {
    "en": "Target host IDE/CLI (default: `all` installs into both Antigravity and Claude Code)",
    "ja": "対象ホスト環境（既定: `all` で Antigravity と Claude Code の両方に導入）",
    "ko": "대상 호스트 환경 (기본값: `all`은 Antigravity와 Claude Code 모두에 설치)",
    "es": "Entorno anfitrión destino (por defecto `all` instala en Antigravity y Claude Code)",
    "fr": "Hôte cible (défaut : `all` installe dans Antigravity et Claude Code)",
    "de": "Ziel-Hostumgebung (Standard: `all` installiert in Antigravity und Claude Code)"
  },
  "目标站点": {
    "en": "Target origin URL",
    "ja": "対象オリジン URL",
    "ko": "대상 사이트 주소",
    "es": "Sitio de destino",
    "fr": "Site cible",
    "de": "Ziel-URL"
  },
  "直接打印原始流式响应内容": {
    "en": "Print raw streaming response frames directly",
    "ja": "生のストリーミング応答をそのまま出力",
    "ko": "원본 스트리밍 응답 내용을 그대로 출력",
    "es": "Imprimir respuesta en streaming sin procesar",
    "fr": "Afficher directement le flux brut",
    "de": "Rohe Streaming-Antwort direkt ausgeben"
  },
  "直接粘贴的 Cookie、cURL 或 Netscape 文本": {
    "en": "Directly pasted Cookie header, cURL command, or Netscape cookie text",
    "ja": "直接貼り付けた Cookie・cURL・Netscape 形式テキスト",
    "ko": "직접 붙여넣은 Cookie, cURL 또는 Netscape 텍스트",
    "es": "Texto Cookie, cURL o Netscape pegado directamente",
    "fr": "Texte Cookie, cURL ou Netscape collé directement",
    "de": "Direkt eingefügter Cookie-, cURL- oder Netscape-Text"
  },
  "示例中直接嵌入明文 API Key": {
    "en": "Embed plaintext API key directly in snippets",
    "ja": "コード例に平文 API キーを直接埋め込む",
    "ko": "예제 코드에 평문 API Key 직접 포함",
    "es": "Incrustar clave API en texto plano en los ejemplos",
    "fr": "Intégrer directement la clé API en clair dans les exemples",
    "de": "Klartext-API-Key direkt in Beispiele einbetten"
  },
  "示例使用的 Vertex 模型名": {
    "en": "Vertex model ID used in code snippets",
    "ja": "コード例で使用する Vertex モデル名",
    "ko": "예제에 사용할 Vertex 모델명",
    "es": "Nombre de modelo Vertex usado en los ejemplos",
    "fr": "Nom du modèle Vertex utilisé dans les exemples",
    "de": "Vertex-Modellname für die Codebeispiele"
  },
  "禁用(仅Header)": {
    "en": "disabled (header only)",
    "ja": "無効(Headerのみ)",
    "ko": "비활성(Header 전용)",
    "es": "desactivado (solo Header)",
    "fr": "désactivé (Header seul)",
    "de": "deaktiviert (nur Header)"
  },
  "禁用全屏 TUI，回退为经典行式 REPL": {
    "en": "Disable full-screen TUI and use classic line-based REPL",
    "ja": "フルスクリーン TUI を無効化し、従来の行入力 REPL を使用",
    "ko": "풀스크린 TUI를 끄고 클래식 줄 단위 REPL로 실행",
    "es": "Desactivar TUI a pantalla completa y usar REPL clásico por líneas",
    "fr": "Désactiver le TUI plein écran et utiliser le REPL classique",
    "de": "Vollbild-TUI deaktivieren und klassisches Zeilen-REPL nutzen"
  },
  "禁用后续遇到 1061 过期时从本地 Chrome 后台自动续期": {
    "en": "Disable automatic background cookie renewal from local Chrome upon 1061 expiry",
    "ja": "1061 期限切れ発生時のローカル Chrome からの自動バックグラウンド更新を無効化",
    "ko": "이후 1061 만료 시 로컬 Chrome 백그라운드 자동 갱신 비활성화",
    "es": "Desactivar autorrenovación en segundo plano desde Chrome local ante expiración 1061",
    "fr": "Désactiver le renouvellement auto depuis Chrome local en cas d'expiration 1061",
    "de": "Automatische Hintergrund-Erneuerung aus Chrome bei 1061-Ablauf deaktivieren"
  },
  "签发发给云端使用的 HMAC-SHA256 限时/限权/限 IP 短期接入令牌": {
    "en": "Mint an HMAC-SHA256 short-lived access token with TTL, scope, and IP restrictions",
    "ja": "有効期限・権限・IP 制限付きの短期 HMAC-SHA256 アクセストークンを発行",
    "ko": "유효기간·권한·IP 제한이 적용된 단기 HMAC-SHA256 접속 토큰 발급",
    "es": "Emitir un token temporal HMAC-SHA256 con límite de tiempo, permisos e IP",
    "fr": "Émettre un jeton court HMAC-SHA256 limité en durée, droits et IP",
    "de": "Kurzlebiges HMAC-SHA256-Zugriffstoken mit Zeit-, Scope- und IP-Limit ausstellen"
  },
  "管理 Gemini Web MCP 会话绑定、查看当前账号实时可选模型（`/gemini-mcp models`）、绑定分享短链（`bind`）或开关轻量 Subagent 转发。": {
    "en": "Manage Gemini Web MCP session bindings, list live selectable models (`/gemini-mcp models`), bind share links (`bind`), or toggle lightweight Subagent forwarding.",
    "ja": "Gemini Web MCP のセッション紐付け管理、利用可能モデル一覧（`/gemini-mcp models`）、共有リンク紐付け（`bind`）、軽量 Subagent 転送の切替を行います。",
    "ko": "Gemini Web MCP 세션 바인딩 관리, 계정 실시간 선택 가능 모델 확인(`/gemini-mcp models`), 공유 링크 바인딩(`bind`) 또는 경량 Subagent 전달을 전환합니다.",
    "es": "Gestiona vínculos de sesión MCP de Gemini Web, lista modelos disponibles (`/gemini-mcp models`), enlaza URL compartidas (`bind`) o alterna el reenvío Subagent.",
    "fr": "Gérez la liaison de session Gemini Web MCP, listez les modèles (`/gemini-mcp models`), liez un lien partagé (`bind`) ou basculez le relais Subagent.",
    "de": "Gemini-Web-MCP-Sitzungsbindung verwalten, Live-Modelle anzeigen (`/gemini-mcp models`), Share-Links binden (`bind`) oder Subagent-Relay umschalten."
  },
  "管理 Vertex AI 网关 API Key（list/create/rotate/revoke）": {
    "en": "Manage Vertex AI gateway API keys (list/create/rotate/revoke)",
    "ja": "Vertex AI ゲートウェイ API キーを管理（list/create/rotate/revoke）",
    "ko": "Vertex AI 게이트웨이 API Key 관리 (list/create/rotate/revoke)",
    "es": "Gestionar claves API de la pasarela Vertex AI (list/create/rotate/revoke)",
    "fr": "Gérer les clés API de la passerelle Vertex AI (list/create/rotate/revoke)",
    "de": "Vertex-AI-Gateway-API-Keys verwalten (list/create/rotate/revoke)"
  },
  "管理加固型公网远程 HTTP/SSE MCP 网关（兼容 Tailscale Funnel HTTPS 443 h2 与 Caddy 反代）": {
    "en": "Manage hardened remote HTTP/SSE MCP gateway (compatible with Tailscale Funnel HTTPS 443 h2 & Caddy reverse proxy)",
    "ja": "強化型リモート HTTP/SSE MCP ゲートウェイを管理（Tailscale Funnel HTTPS 443 h2・Caddy リバースプロキシ対応）",
    "ko": "보안 강화 원격 HTTP/SSE MCP 게이트웨이 관리 (Tailscale Funnel HTTPS 443 h2 및 Caddy 리버스 프록시 호환)",
    "es": "Gestionar pasarela remota blindada HTTP/SSE MCP (compatible con Tailscale Funnel HTTPS 443 h2 y Caddy)",
    "fr": "Gérer la passerelle distante durcie HTTP/SSE MCP (compatible Tailscale Funnel HTTPS 443 h2 et Caddy)",
    "de": "Gehärtetes Remote-HTTP/SSE-MCP-Gateway verwalten (kompatibel mit Tailscale Funnel HTTPS 443 h2 & Caddy)"
  },
  "精准回滚移除由 agx connect 写入的提供商配置块": {
    "en": "Cleanly roll back and remove provider config blocks written by `agx connect`",
    "ja": "`agx connect` が書き込んだプロバイダ設定ブロックのみを安全に削除",
    "ko": "`agx connect`가 작성한 제공자 설정 블록만 정확히 롤백 및 제거",
    "es": "Revertir y eliminar limpiamente el bloque escrito por `agx connect`",
    "fr": "Retirer proprement le bloc de configuration ajouté par `agx connect`",
    "de": "Von `agx connect` geschriebene Provider-Konfigurationsblöcke sauber entfernen"
  },
  "系统剪贴板不可用（仅 macOS pbcopy 支持）": {
    "en": "System clipboard unavailable (clipboard helper failed)"
  },
  "系统剪贴板不可用（仅 macOS pbcopy 支持）。": {
    "en": "System clipboard unavailable."
  },
  "终止正在运行的后台任务 Worker，保留已完成的会话上下文坐标。": {
    "en": "Terminate a running background task worker while preserving completed conversation coordinates.",
    "ja": "実行中のバックグラウンドタスク Worker を終了します（完了済みの会話文脈座標は保持）。",
    "ko": "실행 중인 백그라운드 작업 Worker를 종료하며 완료된 대화 컨텍스트 좌표는 유지합니다.",
    "es": "Termina un worker de tarea en ejecución conservando las coordenadas de conversación completadas.",
    "fr": "Arrête un worker de tâche en cours tout en conservant les coordonnées de conversation acquises.",
    "de": "Beendet einen laufenden Hintergrund-Task-Worker und behält abgeschlossene Sitzungskoordinaten bei."
  },
  "终端输出完整令牌而不打码": {
    "en": "Print full tokens without masking",
    "ja": "トークンをマスクせず全文出力",
    "ko": "토큰을 마스킹하지 않고 전체 출력",
    "es": "Mostrar tokens completos sin ocultar",
    "fr": "Afficher les jetons complets sans masquage",
    "de": "Vollständige Tokens unmaskiert ausgeben"
  },
  "终端颜色模式: auto(TTY 自动开启) / always / never": {
    "en": "Terminal color mode: `auto` (TTY auto-detect) / `always` / `never`",
    "ja": "ターミナルカラー表示: `auto`(TTY 自動判定) / `always` / `never`",
    "ko": "터미널 색상 모드: `auto`(TTY 자동 활성화) / `always` / `never`",
    "es": "Modo de color en terminal: `auto` (TTY automático) / `always` / `never`",
    "fr": "Couleur du terminal : `auto` (détection TTY) / `always` / `never`",
    "de": "Terminal-Farbmodus: `auto` (TTY automatisch) / `always` / `never`"
  },
  "编号超出范围。": {
    "en": "Index out of range.",
    "ja": "番号が範囲外です。",
    "ko": "번호가 범위를 벗어났습니다.",
    "es": "Número fuera de rango.",
    "fr": "Numéro hors limites.",
    "de": "Nummer außerhalb des gültigen Bereichs."
  },
  "缺失:": {
    "en": "missing:",
    "ja": "不足:",
    "ko": "누락:",
    "es": "falta:",
    "fr": "manquant :",
    "de": "fehlt:"
  },
  "缺少": {
    "en": "missing",
    "ja": "不足",
    "ko": "누락",
    "es": "falta",
    "fr": "manquant",
    "de": "fehlt"
  },
  "缺少 ": {
    "en": "missing ",
    "ja": "不足: ",
    "ko": "누락: ",
    "es": "falta ",
    "fr": "manquant : ",
    "de": "fehlt: "
  },
  "缺少回复内容：请提供 `prompt`、`questionnaire_answers`、`action_choice` 或 `elicitation_index`。": {
    "en": "Missing reply payload: provide `prompt`, `questionnaire_answers`, `action_choice`, or `elicitation_index`."
  },
  "缺少必填参数 `conversation`（支持 c_xxx、网页 URL 或 share.gemini.google 分享短链）。": {
    "en": "Missing required parameter `conversation` (accepts `c_xxx`, web URL, or `share.gemini.google` link)."
  },
  "缺少必填参数 `prompt`。": {
    "en": "Missing required parameter `prompt`."
  },
  "网关 ·": {
    "en": " gateway ·",
    "ja": " ゲートウェイ ·",
    "ko": " 게이트웨이 ·",
    "es": " pasarela ·",
    "fr": " passerelle ·",
    "de": " Gateway ·"
  },
  " 网关 · ": {
    "en": " gateway · ",
    "ja": " ゲートウェイ · ",
    "ko": " 게이트웨이 · ",
    "es": " pasarela · ",
    "fr": " passerelle · ",
    "de": " Gateway · "
  },
  "联网重新同步并校验登录态": {
    "en": "Re-sync online and verify live login status",
    "ja": "オンラインで再同期してログイン状態を検証",
    "ko": "온라인으로 재동기화하고 로그인 상태 검증",
    "es": "Resincronizar en línea y verificar el estado de sesión",
    "fr": "Resynchroniser en ligne et vérifier la connexion",
    "de": "Online neu synchronisieren und Anmeldestatus prüfen"
  },
  "自动扫描本机 Chrome 登录态直连（含过期自动续期），或从剪贴板/文件导入 Cookie": {
    "en": "Auto-scan local Chrome/Chromium login session (with seamless auto-renewal), or import cookies from clipboard/file",
    "ja": "ローカル Chrome/Chromium のログイン状態を自動検出・直結（自動更新付き）、またはクリップボード/ファイルから Cookie を導入",
    "ko": "로컬 Chrome/Chromium 로그인 세션 자동 연결(만료 시 자동 갱신 포함) 또는 클립보드/파일에서 Cookie 가져오기",
    "es": "Detectar sesión local de Chrome/Chromium automáticamente (con autorrenovación) o importar Cookie desde portapapeles/archivo",
    "fr": "Détecter automatiquement la session Chrome/Chromium locale (avec renouvellement auto) ou importer depuis presse-papiers/fichier",
    "de": "Lokale Chrome/Chromium-Sitzung automatisch verbinden (inkl. Auto-Erneuerung) oder Cookies aus Zwischenablage/Datei importieren"
  },
  "自动扫描浏览器 Cookie 仅支持 macOS 与 Linux（Windows 因 Chrome v20 App-Bound 保护请用 Copy as cURL）。": {
    "en": "Automatic browser cookie scan is supported on macOS and Linux (on Windows, use Copy as cURL due to Chrome v20 App-Bound encryption).",
    "ja": "ブラウザ Cookie の自動スキャンは macOS と Linux に対応しています（Windows は Chrome v20 App-Bound 保護のため Copy as cURL を使用してください）。",
    "ko": "브라우저 Cookie 자동 스캔은 macOS와 Linux를 지원합니다 (Windows는 Chrome v20 App-Bound 보호로 인해 Copy as cURL을 사용하세요).",
    "es": "El escaneo automático de cookies es compatible con macOS y Linux (en Windows usa Copy as cURL por el cifrado App-Bound v20).",
    "fr": "Le scan auto des cookies fonctionne sur macOS et Linux (sous Windows, utilisez Copy as cURL en raison du chiffrement App-Bound v20).",
    "de": "Automatischer Cookie-Scan wird unter macOS und Linux unterstützt (unter Windows wegen Chrome v20 App-Bound bitte Copy as cURL nutzen)."
  },
  "自动抓取登录态页面参数、XSRF、灰度开关与可用模型": {
    "en": "Fetch authenticated page parameters, XSRF token, feature flags, and available models",
    "ja": "ログイン済みページ設定・XSRF・機能フラグ・利用可能モデルを自動取得",
    "ko": "로그인 페이지 매개변수, XSRF, 기능 플래그 및 사용 가능 모델 자동 동기화",
    "es": "Sincronizar parámetros de página, XSRF, flags y modelos disponibles",
    "fr": "Synchroniser paramètres de page, jeton XSRF, flags et modèles disponibles",
    "de": "Seitenparameter, XSRF-Token, Feature-Flags und verfügbare Modelle abrufen"
  },
  "自动拉起本地网关并以零污染隔离环境启动 agy / claude / codex / opencode（会话内 `/model` 直走 agx）": {
    "en": "Auto-start local gateway and launch `agy` / `claude` / `codex` / `opencode` in a zero-pollution isolated session (`/model` routed through agx)",
    "ja": "ローカルゲートウェイを自動起動し、既存環境を汚さず `agy` / `claude` / `codex` / `opencode` を分離起動（`/model` が agx 直結）",
    "ko": "로컬 게이트웨이를 자동 시작하고 기존 설정 오염 없이 `agy` / `claude` / `codex` / `opencode` 격리 실행 (`/model`이 agx로 연결)",
    "es": "Iniciar pasarela local y lanzar `agy` / `claude` / `codex` / `opencode` en entorno aislado sin contaminar tu config (`/model` vía agx)",
    "fr": "Démarrer la passerelle locale et lancer `agy` / `claude` / `codex` / `opencode` en session isolée propre (`/model` routé vers agx)",
    "de": "Lokales Gateway automatisch starten und `agy` / `claude` / `codex` / `opencode` isoliert ohne Konfig-Änderung starten (`/model` über agx)"
  },
  "自定义内容不能为空。": {
    "en": "Custom answer cannot be empty.",
    "ja": "入力内容は空にできません。",
    "ko": "직접 입력 내용은 비워 둘 수 없습니다.",
    "es": "La respuesta personalizada no puede estar vacía.",
    "fr": "La réponse personnalisée ne peut pas être vide.",
    "de": "Die eigene Eingabe darf nicht leer sein."
  },
  "自定义固定 API Key": {
    "en": "Custom fixed API key",
    "ja": "カスタム固定 API キー",
    "ko": "사용자 지정 고정 API Key",
    "es": "Clave API fija personalizada",
    "fr": "Clé API fixe personnalisée",
    "de": "Benutzerdefinierter fester API-Key"
  },
  "自定义输入为空，已返回选项列表": {
    "en": "Custom input empty; returned to option list",
    "ja": "入力が空のため選択肢一覧に戻りました",
    "ko": "입력이 비어 있어 옵션 목록으로 돌아왔습니다",
    "es": "Entrada vacía; volviendo a la lista de opciones",
    "fr": "Saisie vide ; retour à la liste d'options",
    "de": "Eingabe leer; zurück zur Optionsliste"
  },
  "若传了 model/effort，是否持久保存为该 session_key 后续轮次的默认 MCP 模型": {
    "en": "When `model`/`effort` is provided, whether to persist it as the default MCP model for future turns of this `session_key`",
    "ja": "`model`/`effort` 指定時、この `session_key` の次回以降の既定 MCP モデルとして保存するか",
    "ko": "`model`/`effort` 전달 시 해당 `session_key`의 후속 턴 기본 MCP 모델로 영구 저장할지 여부",
    "es": "Si se pasa `model`/`effort`, guardarlo como predeterminado para futuros turnos de este `session_key`",
    "fr": "Si `model`/`effort` est fourni, l'enregistrer par défaut pour les prochains tours de ce `session_key`",
    "de": "Falls `model`/`effort` angegeben, als Standard für künftige Runden dieses `session_key` speichern"
  },
  "要启动的客户端 CLI (agy / claude / codex / opencode)": {
    "en": "Target client CLI to launch (`agy` / `claude` / `codex` / `opencode`)",
    "ja": "起動するクライアント CLI (`agy` / `claude` / `codex` / `opencode`)",
    "ko": "실행할 클라이언트 CLI (`agy` / `claude` / `codex` / `opencode`)",
    "es": "CLI cliente a iniciar (`agy` / `claude` / `codex` / `opencode`)",
    "fr": "CLI client à lancer (`agy` / `claude` / `codex` / `opencode`)",
    "de": "Zu startendes Client-CLI (`agy` / `claude` / `codex` / `opencode`)"
  },
  "解码": {
    "en": "decode",
    "ja": "デコード",
    "ko": "디코드",
    "es": "decod.",
    "fr": "décod.",
    "de": "Decode"
  },
  "触控板滚动+划选复制:开": {
    "en": "Trackpad scroll + drag-copy:ON",
    "ja": "トラックパッド+選択コピー:ON",
    "ko": "트랙패드 스크롤+드래그 복사:켜짐",
    "es": "Scroll trackpad + copiar:ON",
    "fr": "Pavé tactile + copie souris:ON",
    "de": "Trackpad-Scroll + Kopieren:EIN"
  },
  "警告: 已保存 Cookie，但服务端判定当前会话未登录或已过期。请确认浏览器已登录 https://gemini.google.com/agent 后重新运行 `agx login`。": {
    "en": "Warning: Cookies saved, but Google reports the session is not logged in or has expired. Sign in to https://gemini.google.com/agent in your browser and run `agx login` again.",
    "ja": "警告: Cookie は保存されましたが、サーバー側で未ログインまたは期限切れと判定されました。ブラウザで https://gemini.google.com/agent にログインしてから再度 `agx login` を実行してください。",
    "ko": "경고: Cookie는 저장되었으나 서버에서 미로그인 또는 만료 상태로 판정했습니다. 브라우저에서 https://gemini.google.com/agent 로그인 후 다시 `agx login`을 실행하세요.",
    "es": "Advertencia: Cookies guardadas, pero la sesión no está activa o caducó. Inicia sesión en https://gemini.google.com/agent y ejecuta `agx login`.",
    "fr": "Attention : Cookies enregistrés, mais la session est expirée ou non connectée. Connectez-vous sur https://gemini.google.com/agent puis relancez `agx login`.",
    "de": "Warnung: Cookies gespeichert, aber die Sitzung ist abgelaufen oder nicht angemeldet. Bitte im Browser unter https://gemini.google.com/agent anmelden und `agx login` erneut ausführen."
  },
  "设置或重置默认的模型、effort、传输模式与 Agent 模式": {
    "en": "Set or reset default model, effort, transport channel, and Agent sub-mode",
    "ja": "既定のモデル・effort・通信モード・Agent サブモードを設定またはリセット",
    "ko": "기본 모델, effort, 전송 모드 및 Agent 하위 모드 설정 또는 초기화",
    "es": "Configurar o restablecer modelo, effort, transporte y modo Agent predeterminados",
    "fr": "Définir ou réinitialiser le modèle, l'effort, le transport et le mode Agent par défaut",
    "de": "Standardmodell, Effort, Transportmodus und Agent-Modus festlegen oder zurücksetzen"
  },
  "详情": {
    "en": "Details",
    "ja": "詳細",
    "ko": "세부 정보",
    "es": "Detalles",
    "fr": "Détails",
    "de": "Details"
  },
  "语言代码 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)，或 `export` 导出全量文案 JSON": {
    "en": "Language code (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`), or `export` to dump full catalog JSON",
    "ja": "言語コード (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`)、または `export` で全翻訳 JSON を出力",
    "ko": "언어 코드 (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`) 또는 전체 번역 JSON 내보내기용 `export`",
    "es": "Código de idioma (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`), o `export` para exportar JSON completo",
    "fr": "Code langue (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`), ou `export` pour exporter le catalogue JSON",
    "de": "Sprachcode (`auto` / `en` / `zh-CN` / `zh-TW` / `ja` / `ko` / `es` / `fr` / `de`) oder `export` für vollständiges JSON"
  },
  "请传入整数秒数（范围 15 ~ 7200，例如 `/timeout 1200`）。": {
    "en": "Please pass an integer in seconds (range 15 ~ 7200, e.g. `/timeout 1200`).",
    "ja": "整数の秒数を指定してください（範囲 15〜7200、例: `/timeout 1200`）。",
    "ko": "정수 초 값을 입력하세요 (범위 15 ~ 7200, 예: `/timeout 1200`).",
    "es": "Indica un número entero en segundos (rango 15 ~ 7200, ej. `/timeout 1200`).",
    "fr": "Veuillez indiquer un nombre entier en secondes (15 à 7200, ex. `/timeout 1200`).",
    "de": "Bitte eine Ganzzahl in Sekunden angeben (15 ~ 7200, z. B. `/timeout 1200`)."
  },
  "请切到浏览器已登录的 https://gemini.google.com/agent：": {
    "en": "Switch to your browser signed in at https://gemini.google.com/agent:",
    "ja": "ログイン済みのブラウザ https://gemini.google.com/agent を開いてください：",
    "ko": "브라우저에서 로그인된 https://gemini.google.com/agent 페이지로 이동하세요:",
    "es": "Ve en tu navegador a https://gemini.google.com/agent con sesión iniciada:",
    "fr": "Ouvrez https://gemini.google.com/agent connecté dans votre navigateur :",
    "de": "Wechseln Sie im Browser zur angemeldeten Seite https://gemini.google.com/agent:"
  },
  "请在终端运行 `agx login` 导入并同步最新浏览器 Cookie。": {
    "en": "Run `agx login` in your terminal to import and sync the latest browser cookies.",
    "ja": "ターミナルで `agx login` を実行し、最新のブラウザ Cookie を同期してください。",
    "ko": "터미널에서 `agx login`을 실행해 최신 브라우저 Cookie를 동기화하세요.",
    "es": "Ejecuta `agx login` en tu terminal para sincronizar las cookies más recientes.",
    "fr": "Exécutez `agx login` dans le terminal pour synchroniser les cookies du navigateur.",
    "de": "Führen Sie `agx login` im Terminal aus, um aktuelle Browser-Cookies zu synchronisieren."
  },
  "请审阅操作详情后按 ↑/↓ 选择 · Enter 发送决定 · Esc 取消": {
    "en": "Review action details carefully · ↑/↓ select · Enter submit · Esc cancel",
    "ja": "操作詳細を確認のうえ ↑/↓ で選択 · Enter で送信 · Esc でキャンセル",
    "ko": "작업 세부 정보를 검토한 뒤 ↑/↓ 선택 · Enter 결정 전송 · Esc 취소",
    "es": "Revisa los detalles · ↑/↓ elegir · Enter enviar decisión · Esc cancelar",
    "fr": "Vérifiez les détails · ↑/↓ choisir · Entrée envoyer · Échap annuler",
    "de": "Details prüfen · ↑/↓ wählen · Enter bestätigen · Esc abbrechen"
  },
  "请指定要读取的配置键，例如: `agx config get defaults.model`": {
    "en": "Specify a configuration key to read, e.g. `agx config get defaults.model`",
    "ja": "読み取る設定キーを指定してください（例: `agx config get defaults.model`）",
    "ko": "읽을 설정 키를 지정하세요. 예: `agx config get defaults.model`",
    "es": "Especifica la clave de configuración a leer, ej. `agx config get defaults.model`",
    "fr": "Indiquez la clé de configuration à lire, ex. `agx config get defaults.model`",
    "de": "Bitte den zu lesenden Konfigurationsschlüssel angeben, z. B. `agx config get defaults.model`"
  },
  "请按 Ctrl+Q 退出后在终端执行一次 `agx login` 自动连接本机 Chrome，之后即可自动无感续期。": {
    "en": "Press Ctrl+Q to exit and run `agx login` once in your terminal to bind local Chrome for seamless auto-renewal.",
    "ja": "Ctrl+Q で終了後、ターミナルで一度 `agx login` を実行して Chrome を連携すると、以降は自動更新されます。",
    "ko": "Ctrl+Q로 종료한 뒤 터미널에서 `agx login`을 한 번 실행해 로컬 Chrome을 연결하면 이후 자동으로 갱신됩니다.",
    "es": "Pulsa Ctrl+Q para salir y ejecuta `agx login` una vez para vincular Chrome con autorrenovación.",
    "fr": "Quittez avec Ctrl+Q puis lancez `agx login` une fois pour lier Chrome avec renouvellement auto.",
    "de": "Mit Ctrl+Q beenden und einmal `agx login` im Terminal ausführen, um Chrome für Auto-Erneuerung zu binden."
  },
  "请按 Ctrl+Q 退出后在终端执行一次 `agx login`（在系统钥匙串弹窗点“始终允许”绑定 Chrome），之后 resume 与对话均会自动续期。": {
    "en": "Press Ctrl+Q to exit and run `agx login` once (click 'Always Allow' on the macOS Keychain prompt to bind Chrome); future resume & chat turns will auto-renew.",
    "ja": "Ctrl+Q で終了後、ターミナルで `agx login` を実行（キーチェーンの確認で「常に許可」を選択）すると、以降は自動でセッション更新されます。",
    "ko": "Ctrl+Q로 종료 후 터미널에서 `agx login`을 실행(키체인 팝업에서 '항상 허용' 클릭)하면 이후 resume 및 대화가 자동 갱신됩니다.",
    "es": "Sal con Ctrl+Q y ejecuta `agx login` (elige 'Permitir siempre' en el llavero de macOS); las sesiones se renovarán solas.",
    "fr": "Quittez avec Ctrl+Q et lancez `agx login` (cliquez sur « Toujours autoriser » dans le trousseau macOS) pour activer le renouvellement auto.",
    "de": "Mit Ctrl+Q beenden und `agx login` ausführen (im Schlüsselbund „Immer erlauben“ wählen), um die automatische Erneuerung zu aktivieren."
  },
  "请提供 Cookie 字符串、--file PATH 或 --from-stdin。": {
    "en": "Provide a cookie string, `--file PATH`, or `--from-stdin`.",
    "ja": "Cookie 文字列、`--file PATH`、または `--from-stdin` を指定してください。",
    "ko": "Cookie 문자열, `--file PATH` 또는 `--from-stdin`을 제공하세요.",
    "es": "Proporciona una cadena Cookie, `--file PATH` o `--from-stdin`.",
    "fr": "Fournissez une chaîne Cookie, `--file PATH` ou `--from-stdin`.",
    "de": "Bitte Cookie-String, `--file PATH` oder `--from-stdin` angeben."
  },
  "请提供 `action_choice`（例如卡片中的 '允许' 或 '不允许'）。": {
    "en": "Please provide `action_choice` (matching one of the confirmation card buttons, e.g. 'Allow' or 'Deny')."
  },
  "请提供提示词，例如: agx chat \"你好\"，或通过管道传入。": {
    "en": "Please provide a prompt, e.g. `agx chat \"Hello\"`, or pipe via stdin.",
    "ja": "プロンプトを指定してください（例: `agx chat \"こんにちは\"`、またはパイプ入力）。",
    "ko": "프롬프트를 입력하세요. 예: `agx chat \"안녕\"` 또는 파이프 전달.",
    "es": "Proporciona un prompt, ej. `agx chat \"Hola\"`, o pásalo por tubería.",
    "fr": "Veuillez fournir un prompt, ex. `agx chat \"Bonjour\"`, ou via stdin.",
    "de": "Bitte einen Prompt angeben, z. B. `agx chat \"Hallo\"`, oder per Pipe übergeben."
  },
  "请提供要吊销的 Key ID、名称或前缀。": {
    "en": "Please provide the Key ID, name, or prefix to revoke.",
    "ja": "失効させるキーの ID・名前・プレフィックスを指定してください。",
    "ko": "폐기할 키 ID, 이름 또는 접두사를 지정하세요.",
    "es": "Indica el ID, nombre o prefijo de la clave a revocar.",
    "fr": "Indiquez l'ID, le nom ou le préfixe de la clé à révoquer.",
    "de": "Bitte Key-ID, Namen oder Präfix zum Widerrufen angeben."
  },
  "请求未返回有效 JSON 帧": {
    "en": "Request did not return any valid JSON frames"
  },
  "请输入自定义回答:": {
    "en": "Enter your custom answer:",
    "ja": "回答を入力してください:",
    "ko": "직접 답변을 입력하세요:",
    "es": "Escribe tu respuesta personalizada:",
    "fr": "Entrez votre réponse personnalisée :",
    "de": "Eigene Antwort eingeben:"
  },
  "读取 @file 附件失败": {
    "en": "Failed to Read @file Attachment",
    "ja": "@file 添付の読込失敗",
    "ko": "@file 첨부 파일 읽기 실패",
    "es": "Error al leer adjunto @file",
    "fr": "Échec de lecture de la pièce jointe @file",
    "de": "@file-Anhang konnte nicht gelesen werden"
  },
  "跳过浏览器数据库扫描，改用剪贴板 Copy as cURL 导入": {
    "en": "Skip browser database scan and import via clipboard Copy as cURL instead",
    "ja": "ブラウザ DB スキャンをスキップし、クリップボードの Copy as cURL から導入",
    "ko": "브라우저 DB 스캔을 건너뛰고 클립보드 Copy as cURL로 가져오기",
    "es": "Omitir escaneo del navegador e importar desde el portapapeles (Copy as cURL)",
    "fr": "Ignorer le scan navigateur et importer depuis le presse-papiers (Copy as cURL)",
    "de": "Browser-DB-Scan überspringen und per Zwischenablage (Copy as cURL) importieren"
  },
  "轮换 256-bit 主密钥与签发种子（所有历史子令牌立即失效）": {
    "en": "Rotate 256-bit master key and signing seed (immediately invalidates all issued child tokens)",
    "ja": "256-bit マスターキーと署名シードをローテーション（発行済みサブトークンはすべて即時失効）",
    "ko": "256비트 마스터 키 및 서명 시드 교체 (기존 발급된 모든 하위 토큰 즉시 무효화)",
    "es": "Rotar clave maestra de 256 bits y semilla HMAC (invalida todos los subtokens anteriores)",
    "fr": "Renouveler la clé maître 256 bits et la graine HMAC (invalide tous les sous-jetons existants)",
    "de": "256-Bit-Master-Key und Signatur-Seed rotieren (alle bisherigen Sub-Tokens sofort ungültig)"
  },
  "轮换主 API Key": {
    "en": "Rotate primary API key",
    "ja": "メイン API キーをローテーション",
    "ko": "기본 API Key 교체",
    "es": "Rotar clave API principal",
    "fr": "Renouveler la clé API principale",
    "de": "Primären API-Key rotieren"
  },
  "轮换生成新的 Vertex API Key": {
    "en": "Rotate and generate a new Vertex API key",
    "ja": "新しい Vertex API キーにローテーション",
    "ko": "새 Vertex API Key로 교체 생성",
    "es": "Rotar y generar nueva clave API Vertex",
    "fr": "Renouveler et générer une nouvelle clé API Vertex",
    "de": "Neuen Vertex-API-Key rotieren und erzeugen"
  },
  "输入 /gw snippet 查看可直接运行的 Vertex curl & Python SDK 代码，或 /gw copy 复制配置": {
    "en": "Type `/gw snippet` for ready-to-run Vertex curl & Python SDK code, or `/gw copy` to copy config",
    "ja": "`/gw snippet` で実行可能な Vertex curl & Python SDK 例を表示、`/gw copy` で設定をコピー",
    "ko": "`/gw snippet`으로 바로 실행 가능한 Vertex curl & Python SDK 예제 확인, `/gw copy`로 설정 복사",
    "es": "Escribe `/gw snippet` para ver ejemplos curl y Python SDK, o `/gw copy` para copiar la config",
    "fr": "Tapez `/gw snippet` pour voir les exemples curl & SDK Python, ou `/gw copy` pour copier",
    "de": "`/gw snippet` für ausführbare curl- & Python-SDK-Beispiele oder `/gw copy` zum Kopieren"
  },
  "输入编号": {
    "en": "enter number",
    "ja": "番号を入力",
    "ko": "번호 입력",
    "es": "ingresa número",
    "fr": "entrez un numéro",
    "de": "Nummer eingeben"
  },
  "输出供本地 Caddyfile 使用的无缓冲反向代理配置块": {
    "en": "Print unbuffered reverse-proxy snippet for local Caddyfile",
    "ja": "ローカル Caddyfile 用の非バッファ型リバースプロキシ設定ブロックを出力",
    "ko": "로컬 Caddyfile용 비버퍼링 리버스 프록시 설정 블록 출력",
    "es": "Mostrar bloque de proxy inverso sin búfer para Caddyfile local",
    "fr": "Afficher le bloc reverse-proxy sans tampon pour Caddyfile local",
    "de": "Ungepufferten Reverse-Proxy-Block für lokales Caddyfile ausgeben"
  },
  "输出完整隐藏路径与主密钥": {
    "en": "Print full secret path and master key",
    "ja": "隠しパス全体とマスターキーを出力",
    "ko": "전체 비밀 경로 및 마스터 키 출력",
    "es": "Mostrar ruta oculta completa y clave maestra",
    "fr": "Afficher le chemin secret complet et la clé maître",
    "de": "Vollständigen Geheimpfad und Master-Key ausgeben"
  },
  "输出排版模式: auto(默认普通回复清洗符号, 真 Markdown 文档原样保留) / plain / raw": {
    "en": "Output formatting: `auto` (clean chat markers, keep real Markdown docs) / `plain` / `raw`",
    "ja": "出力整形モード: `auto`(通常回答の記号を整形し Markdown 文書は保持) / `plain` / `raw`",
    "ko": "출력 포맷 모드: `auto`(일반 답변 기호 정제, 실제 Markdown 문서 유지) / `plain` / `raw`",
    "es": "Formato de salida: `auto` (limpia chat y conserva documentos Markdown reales) / `plain` / `raw`",
    "fr": "Format de sortie : `auto` (nettoie le chat, conserve les vrais documents Markdown) / `plain` / `raw`",
    "de": "Ausgabeformatierung: `auto` (Chat bereinigen, echte Markdown-Dokumente behalten) / `plain` / `raw`"
  },
  "输出格式：text(默认终端排版) / json(单对象结构化JSON) / ndjson(流式事件JSON)": {
    "en": "Output format: `text` (default rich terminal) / `json` (structured JSON object) / `ndjson` (streaming JSON events)",
    "ja": "出力形式: `text`(標準ターミナル整形) / `json`(単一構造化 JSON) / `ndjson`(ストリーム JSON イベント)",
    "ko": "출력 형식: `text`(기본 터미널 포맷) / `json`(단일 구조화 JSON) / `ndjson`(스트리밍 이벤트 JSON)",
    "es": "Formato de salida: `text` (terminal por defecto) / `json` (objeto JSON) / `ndjson` (eventos JSON en streaming)",
    "fr": "Format de sortie : `text` (terminal par défaut) / `json` (objet JSON) / `ndjson` (flux d'événements JSON)",
    "de": "Ausgabeformat: `text` (Terminal-Standard) / `json` (JSON-Objekt) / `ndjson` (Streaming-JSON-Events)"
  },
  "运行中": {
    "en": "running",
    "ja": "稼働中",
    "ko": "실행 중",
    "es": "en ejecución",
    "fr": "actif",
    "de": "läuft"
  },
  "运行中 (内置)": {
    "en": "running (built-in)",
    "ja": "稼働中 (内蔵)",
    "ko": "실행 중 (내장)",
    "es": "activo (integrado)",
    "fr": "actif (intégré)",
    "de": "läuft (integriert)"
  },
  "运行中 (外部进程)": {
    "en": "running (external process)",
    "ja": "稼働中 (外部プロセス)",
    "ko": "실행 중 (외부 프로세스)",
    "es": "activo (proceso externo)",
    "fr": "actif (procesus externe)",
    "de": "läuft (externer Prozess)"
  },
  "近期 Agent 会话": {
    "en": "Recent Agent Sessions",
    "ja": "最近の Agent セッション",
    "ko": "최근 Agent 세션",
    "es": "Sesiones recientes de Agent",
    "fr": "Sessions Agent récentes",
    "de": "Aktuelle Agent-Sitzungen"
  },
  "返回正文最大字符数": {
    "en": "Maximum response body characters returned",
    "ja": "返却する本文の最大文字数",
    "ko": "반환할 본문 최대 글자 수",
    "es": "Máximo de caracteres de texto a devolver",
    "fr": "Nombre maximal de caractères renvoyés",
    "de": "Maximale Zeichenanzahl im Antworttext"
  },
  "进入交互模式（TTY 默认全屏 TUI，加 --classic 使用经典行式 REPL）": {
    "en": "Enter interactive mode (full-screen TUI on TTY by default; add `--classic` for line REPL)",
    "ja": "対話モードを開始（TTY では標準でフルスクリーン TUI、`--classic` で従来 REPL）",
    "ko": "대화형 모드 진입 (TTY 기본 풀스크린 TUI, `--classic` 추가 시 클래식 REPL)",
    "es": "Entrar en modo interactivo (TUI en TTY por defecto; `--classic` para REPL por líneas)",
    "fr": "Mode interactif (TUI plein écran par défaut sur TTY ; `--classic` pour REPL classique)",
    "de": "Interaktiven Modus starten (standardmäßig Vollbild-TUI auf TTY; `--classic` für Zeilen-REPL)"
  },
  "进入全屏交互 TUI（非 TTY 自动回退行式交互）": {
    "en": "Enter full-screen interactive TUI (auto-falls back to line REPL on non-TTY)",
    "ja": "フルスクリーン対話型 TUI を開始（非 TTY では自動的に行入力モードへフォールバック）",
    "ko": "풀스크린 대화형 TUI 진입 (비-TTY 환경에서는 자동으로 줄 단위 모드로 전환)",
    "es": "Abrir TUI interactiva a pantalla completa (en no-TTY usa REPL por líneas)",
    "fr": "Ouvrir le TUI interactif plein écran (repli auto en mode ligne hors TTY)",
    "de": "Interaktives Vollbild-TUI öffnen (ohne TTY automatischer Fallback auf Zeilenmodus)"
  },
  "连续两次 Ctrl+C，已退出交互模式。": {
    "en": "Pressed Ctrl+C twice; exited interactive mode.",
    "ja": "Ctrl+C が2回押されたため対話モードを終了しました。",
    "ko": "Ctrl+C 두 번 입력으로 대화형 모드를 종료했습니다.",
    "es": "Ctrl+C pulsado dos veces; saliendo del modo interactivo.",
    "fr": "Double Ctrl+C détecté ; sortie du mode interactif.",
    "de": "Zweimal Ctrl+C gedrückt; interaktiver Modus beendet."
  },
  "连续无合法请求自动熔断关停分钟数（默认 60，0 为不自动关停）": {
    "en": "Auto-shutdown idle timeout in minutes without valid requests (default: 60; 0 disables)",
    "ja": "有効なリクエストがない場合の自動停止分数（既定: 60、0 で無効）",
    "ko": "유효한 요청이 없을 때 자동 종료할 유휴 시간(분, 기본 60, 0은 비활성)",
    "es": "Minutos de inactividad antes de apagado automático (por defecto 60; 0 desactiva)",
    "fr": "Minutes d'inactivité avant arrêt automatique (défaut : 60 ; 0 désactive)",
    "de": "Leerlaufminuten bis zur automatischen Abschaltung (Standard: 60; 0 deaktiviert)"
  },
  "退出 TUI": {
    "en": "Exit TUI",
    "ja": "TUI を終了",
    "ko": "TUI 종료",
    "es": "Salir de la TUI",
    "fr": "Quitter le TUI",
    "de": "TUI beenden"
  },
  "退出 TUI（自动关闭内置网关）": {
    "en": "Exit TUI (automatically stops built-in gateway)",
    "ja": "TUI を終了（内蔵ゲートウェイも自動停止）",
    "ko": "TUI 종료 (내장 게이트웨이 자동 종료)",
    "es": "Salir de la TUI (cierra automáticamente la pasarela integrada)",
    "fr": "Quitter le TUI (arrête automatiquement la passerelle intégrée)",
    "de": "TUI beenden (stoppt integriertes Gateway automatisch)"
  },
  "退出交互模式": {
    "en": "Exit interactive mode",
    "ja": "対話モードを終了",
    "ko": "대화형 모드 종료",
    "es": "Salir del modo interactivo",
    "fr": "Quitter le mode interactif",
    "de": "Interaktiven Modus beenden"
  },
  "退出交互模式（以 // 开头可发送字面 / 文本）": {
    "en": "Exit interactive mode (prefix with `//` to send literal leading `/`)",
    "ja": "対話モードを終了（先頭に `//` を付けると通常の `/` テキストとして送信）",
    "ko": "대화형 모드 종료 (`//`로 시작하면 일반 `/` 텍스트로 전송)",
    "es": "Salir del modo interactivo (usa `//` al inicio para enviar `/` literal)",
    "fr": "Quitter le mode interactif (préfixez par `//` pour envoyer un `/` littéral)",
    "de": "Interaktiven Modus beenden (`//` voranstellen, um literales `/` zu senden)"
  },
  "选择一项后续方向：": {
    "en": "Choose a follow-up direction:",
    "ja": "次のアクションを選択してください：",
    "ko": "후속 방향을 선택하세요:",
    "es": "Elige una dirección a seguir:",
    "fr": "Choisissez une piste de suivi :",
    "de": "Nächsten Schritt auswählen:"
  },
  "选择一项继续": {
    "en": "Select an option to continue",
    "ja": "続行する項目を選択",
    "ko": "계속할 항목 선택",
    "es": "Elige una opción para continuar",
    "fr": "Choisissez une option pour continuer",
    "de": "Option zum Fortfahren wählen"
  },
  "选择面板 ·": {
    "en": " picker ·",
    "ja": " 選択パネル ·",
    "ko": " 선택 패널 ·",
    "es": " panel ·",
    "fr": " panneau ·",
    "de": " Panel ·"
  },
  " 选择面板 · ": {
    "en": " picker · ",
    "ja": " 選択パネル · ",
    "ko": " 선택 패널 · ",
    "es": " panel · ",
    "fr": " panneau · ",
    "de": " Panel · "
  },
  "通过 batchexecute MaZiqc 列出 Agent 会话": {
    "en": "List Agent conversations via batchexecute MaZiqc",
    "ja": "batchexecute MaZiqc 経由で Agent セッション一覧を表示",
    "ko": "batchexecute MaZiqc를 통해 Agent 세션 목록 조회",
    "es": "Listar sesiones de Agent mediante batchexecute MaZiqc",
    "fr": "Lister les sessions Agent via batchexecute MaZiqc",
    "de": "Agent-Sitzungen über batchexecute MaZiqc auflisten"
  },
  "通道就绪状态": {
    "en": "Transport Channel Readiness",
    "ja": "通信チャネル準備状態",
    "ko": "전송 채널 준비 상태",
    "es": "Disponibilidad de canales",
    "fr": "État des canaux de transport",
    "de": "Kanalbereitschaft"
  },
  "速率": {
    "en": "speed",
    "ja": "速度",
    "ko": "속도",
    "es": "vel.",
    "fr": "débit",
    "de": "Rate"
  },
  "配合 --http 允许短期子令牌走 ?token=": {
    "en": "With `--http`: allow short-lived child tokens via `?token=`",
    "ja": "`--http` 併用時: 短期サブトークンの `?token=` 指定を許可",
    "ko": "`--http`와 함께 사용: 단기 하위 토큰의 `?token=` 전달 허용",
    "es": "Con `--http`: permitir subtokens temporales mediante `?token=`",
    "fr": "Avec `--http` : autoriser les sous-jetons courts via `?token=`",
    "de": "Mit `--http`: kurzlebige Sub-Tokens über `?token=` erlauben"
  },
  "配合 --http 强制只暴露只读 MCP 工具": {
    "en": "With `--http`: expose read-only MCP tools only",
    "ja": "`--http` 併用時: 読取専用 MCP ツールのみを公開",
    "ko": "`--http`와 함께 사용: 읽기 전용 MCP 도구만 노출",
    "es": "Con `--http`: exponer únicamente herramientas MCP de solo lectura",
    "fr": "Avec `--http` : exposer uniquement les outils MCP en lecture seule",
    "de": "Mit `--http`: ausschließlich schreibgeschützte MCP-Tools bereitstellen"
  },
  "配合 --http 指定监听地址（默认 127.0.0.1）": {
    "en": "With `--http`: bind address (default: 127.0.0.1)",
    "ja": "`--http` 併用時: 待受アドレスを指定（既定: 127.0.0.1）",
    "ko": "`--http`와 함께 사용: 바인드 주소 지정 (기본값: 127.0.0.1)",
    "es": "Con `--http`: dirección de escucha (por defecto: 127.0.0.1)",
    "fr": "Avec `--http` : adresse d'écoute (défaut : 127.0.0.1)",
    "de": "Mit `--http`: Bind-Adresse (Standard: 127.0.0.1)"
  },
  "配合 --http 指定监听端口（默认 18088）": {
    "en": "With `--http`: listen port (default: 18088)",
    "ja": "`--http` 併用時: 待受ポートを指定（既定: 18088）",
    "ko": "`--http`와 함께 사용: 리스닝 포트 지정 (기본값: 18088)",
    "es": "Con `--http`: puerto de escucha (por defecto: 18088)",
    "fr": "Avec `--http` : port d'écoute (défaut : 18088)",
    "de": "Mit `--http`: Listen-Port (Standard: 18088)"
  },
  "配合 --http 空闲自动熔断关停分钟数": {
    "en": "With `--http`: idle auto-shutdown timeout in minutes",
    "ja": "`--http` 併用時: アイドル自動停止分数",
    "ko": "`--http`와 함께 사용: 유휴 자동 종료 시간(분)",
    "es": "Con `--http`: minutos de inactividad para apagado automático",
    "fr": "Avec `--http` : minutes d'inactivité avant arrêt automatique",
    "de": "Mit `--http`: Leerlaufminuten bis zur automatischen Abschaltung"
  },
  "配合 --sync 允许无登录态探活": {
    "en": "With `--sync`: allow unauthenticated probing"
  },
  "配合 --verify 允许无登录态探活": {
    "en": "With `--verify`: allow unauthenticated probing"
  },
  "配合 --with-gateway 指定本地网关监听端口": {
    "en": "With `--with-gateway`: local gateway listen port",
    "ja": "`--with-gateway` 併用時: ローカルゲートウェイの待受ポート",
    "ko": "`--with-gateway`와 함께 사용: 로컬 게이트웨이 리스닝 포트",
    "es": "Con `--with-gateway`: puerto de la pasarela local",
    "fr": "Avec `--with-gateway` : port d'écoute de la passerelle locale",
    "de": "Mit `--with-gateway`: Port des lokalen Gateways"
  },
  "配合 --write 时不自动拉起后台网关": {
    "en": "With `--write`: do not auto-start background gateway",
    "ja": "`--write` 併用時: バックグラウンドゲートウェイを自動起動しない",
    "ko": "`--write`와 함께 사용 시 백그라운드 게이트웨이 자동 시작 안 함",
    "es": "Con `--write`: no iniciar automáticamente la pasarela en segundo plano",
    "fr": "Avec `--write` : ne pas démarrer automatiquement la passerelle",
    "de": "Mit `--write`: Hintergrund-Gateway nicht automatisch starten"
  },
  "配合 -i 强制使用经典行式 REPL": {
    "en": "With `-i`: force classic line-based REPL",
    "ja": "`-i` 併用時: 従来の行入力 REPL を強制使用",
    "ko": "`-i`와 함께 사용: 클래식 줄 단위 REPL 강제",
    "es": "Con `-i`: forzar REPL clásico por líneas",
    "fr": "Avec `-i` : forcer le REPL classique en mode ligne",
    "de": "Mit `-i`: klassisches Zeilen-REPL erzwingen"
  },
  "配合 `agx lang export <code>` 指定导出目标语言代码": {
    "en": "Target locale code when running `agx lang export <code>`",
    "ja": "`agx lang export <code>` 実行時の出力対象言語コード",
    "ko": "`agx lang export <code>` 실행 시 내보낼 대상 언어 코드",
    "es": "Código de idioma destino al usar `agx lang export <code>`",
    "fr": "Code langue cible pour `agx lang export <code>`",
    "de": "Ziel-Sprachcode für `agx lang export <code>`"
  },
  "配合 `export` 将语言包写入指定 JSON 文件路径": {
    "en": "Write exported language pack JSON to file path (with `export`)",
    "ja": "`export` 時に言語パックを指定 JSON ファイルへ書き出す",
    "ko": "`export` 시 언어 팩을 지정한 JSON 파일 경로에 저장",
    "es": "Con `export`: guardar paquete de idioma en la ruta JSON indicada",
    "fr": "Avec `export` : écrire le pack de langue dans le fichier JSON indiqué",
    "de": "Mit `export`: Sprachpaket in den angegebenen JSON-Dateipfad schreiben"
  },
  "配合 build 指定插件输出目录": {
    "en": "Output directory for plugin bundle when using `build`",
    "ja": "`build` 時のプラグイン出力先ディレクトリを指定",
    "ko": "`build` 실행 시 플러그인 출력 디렉터리 지정",
    "es": "Directorio de salida del plugin al usar `build`",
    "fr": "Dossier de sortie de l'extension avec `build`",
    "de": "Ausgabeverzeichnis des Plugins bei `build`"
  },
  "配合 init 强制覆盖重写默认模板": {
    "en": "With `init`: overwrite existing file with default config template",
    "ja": "`init` 時に既存ファイルを既定テンプレートで強制上書き",
    "ko": "`init` 시 기존 파일을 기본 템플릿으로 강제 덮어쓰기",
    "es": "Con `init`: sobrescribir archivo existente con la plantilla por defecto",
    "fr": "Avec `init` : écraser le fichier existant avec le modèle par défaut",
    "de": "Mit `init`: bestehende Datei mit Standardvorlage überschreiben"
  },
  "配合 off 关闭整机全部 Tailscale Funnel 暴露": {
    "en": "With `off`: disable all Tailscale Funnel exposures on this machine",
    "ja": "`off` 時にマシン全体の全 Tailscale Funnel 公開を一括停止",
    "ko": "`off` 시 이 기기의 모든 Tailscale Funnel 노출 전체 종료",
    "es": "Con `off`: desactivar toda exposición Tailscale Funnel del equipo",
    "fr": "Avec `off` : couper toutes les expositions Tailscale Funnel de la machine",
    "de": "Mit `off`: gesamte Tailscale-Funnel-Freigabe dieses Rechners beenden"
  },
  "配合 show 以纯 JSON 输出完整有效配置": {
    "en": "With `show`: output full effective configuration as raw JSON",
    "ja": "`show` 時に有効な全設定を純粋な JSON で出力",
    "ko": "`show` 시 전체 유효 설정을 순수 JSON으로 출력",
    "es": "Con `show`: mostrar configuración efectiva completa en JSON puro",
    "fr": "Avec `show` : afficher la configuration effective complète en JSON brut",
    "de": "Mit `show`: gesamte aktive Konfiguration als reines JSON ausgeben"
  },
  "配置与实时模型已刷新": {
    "en": "Configuration & Live Models Refreshed",
    "ja": "設定と利用可能モデルを更新しました",
    "ko": "설정 및 실시간 모델 갱신 완료",
    "es": "Configuración y modelos actualizados",
    "fr": "Configuration et modèles actualisés",
    "de": "Konfiguration & Live-Modelle aktualisiert"
  },
  "配置值（配合 set 使用）": {
    "en": "Configuration value (used with `set`)",
    "ja": "設定値（`set` と併用）",
    "ko": "설정 값 (`set`과 함께 사용)",
    "es": "Valor de configuración (con `set`)",
    "fr": "Valeur de configuration (avec `set`)",
    "de": "Konfigurationswert (für `set`)"
  },
  "配置缺少 signing_secret，请先运行 `agx mcp-http init`。": {
    "en": "Configuration missing `signing_secret`; run `agx mcp-http init` first."
  },
  "配置键（如 defaults.model / auth.browser / network.proxy / tier_mapping.flagship）": {
    "en": "Configuration key (e.g. `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`)",
    "ja": "設定キー（例: `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`）",
    "ko": "설정 키 (예: `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`)",
    "es": "Clave de configuración (ej. `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`)",
    "fr": "Clé de configuration (ex. `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`)",
    "de": "Konfigurationsschlüssel (z. B. `defaults.model` / `auth.browser` / `network.proxy` / `tier_mapping.flagship` / `ui.lang`)"
  },
  "重新向服务端请求实时可用模型清单": {
    "en": "Re-fetch live available model list from server",
    "ja": "サーバーから利用可能モデル一覧を再取得",
    "ko": "서버에서 실시간 사용 가능 모델 목록 다시 요청",
    "es": "Volver a solicitar al servidor la lista de modelos disponibles",
    "fr": "Récupérer à nouveau la liste des modèles disponibles auprès du serveur",
    "de": "Liste verfügbarer Live-Modelle neu vom Server abrufen"
  },
  "重新抓取页面配置、XSRF 与实时模型": {
    "en": "Re-fetch page config, XSRF token, and live models",
    "ja": "ページ設定・XSRF・利用可能モデルを再取得",
    "ko": "페이지 설정, XSRF 및 실시간 모델 다시 가져오기",
    "es": "Volver a sincronizar configuración de página, XSRF y modelos",
    "fr": "Resynchroniser la config de page, le XSRF et les modèles",
    "de": "Seitenkonfiguration, XSRF und Live-Modelle neu abrufen"
  },
  "隐藏思考": {
    "en": "Hidden thoughts",
    "ja": "思考を非表示",
    "ko": "사고 숨김",
    "es": "Pensamiento oculto",
    "fr": "Réflexion masquée",
    "de": "Gedanken ausgeblendet"
  },
  "隐藏思考内容": {
    "en": "Hide thinking output",
    "ja": "思考プロセスを非表示",
    "ko": "사고 과정 내용 숨기기",
    "es": "Ocultar proceso de pensamiento",
    "fr": "Masquer le contenu de réflexion",
    "de": "Gedankeninhalt ausblenden"
  },
  "零污染隔离启动:    agx launch agy      (通过 `--settings '{\"modelProvider\":\"gemini\"}'` 单会话指向本地网关，不改 settings.json)": {
    "en": "Zero-pollution launch:  agx launch agy      (routes single session via `--settings '{\"modelProvider\":\"gemini\"}'` without touching settings.json)",
    "ja": "既存設定を汚さず起動:  agx launch agy      (`--settings '{\"modelProvider\":\"gemini\"}'` で単一セッションのみ接続、settings.json 不変)",
    "ko": "무오염 격리 실행:       agx launch agy      (`--settings '{\"modelProvider\":\"gemini\"}'`로 단일 세션만 연결, settings.json 미수정)",
    "es": "Inicio aislado limpio:      agx launch agy      (usa `--settings '{\"modelProvider\":\"gemini\"}'` por sesión sin tocar settings.json)",
    "fr": "Lancement isolé propre: agx launch agy      (via `--settings '{\"modelProvider\":\"gemini\"}'` sans modifier settings.json)",
    "de": "Isolierter Start:       agx launch agy      (nutzt `--settings '{\"modelProvider\":\"gemini\"}'` ohne settings.json zu ändern)"
  },
  "零污染隔离启动:    agx launch claude   (独立隔离目录，不影响主账号 `~/.claude` 官方订阅登录态)": {
    "en": "Zero-pollution launch:  agx launch claude   (isolated directory; preserves your primary `~/.claude` login)",
    "ja": "既存設定を汚さず起動:  agx launch claude   (独立ディレクトリで起動、メインの `~/.claude` ログインに影響なし)",
    "ko": "무오염 격리 실행:       agx launch claude   (독립 격리 디렉터리 사용, 기존 `~/.claude` 공식 로그인 유지)",
    "es": "Inicio aislado limpio:      agx launch claude   (directorio aislado sin afectar tu sesión oficial en `~/.claude`)",
    "fr": "Lancement isolé propre: agx launch claude   (dossier isolé sans toucher à votre connexion `~/.claude`)",
    "de": "Isolierter Start:       agx launch claude   (isoliertes Verzeichnis ohne Einfluss auf `~/.claude`)"
  },
  "零配置临时启动:    agx launch codex": {
    "en": "Zero-config launch:     agx launch codex",
    "ja": "設定不要の一時起動:    agx launch codex",
    "ko": "무설정 임시 실행:      agx launch codex",
    "es": "Inicio temporal sin config: agx launch codex",
    "fr": "Lancement sans config : agx launch codex",
    "de": "Temporärer Start:       agx launch codex"
  },
  "需有效登录 Cookie 与 SAPISIDHASH": {
    "en": "requires valid login cookies & SAPISIDHASH",
    "ja": "有効なログイン Cookie と SAPISIDHASH が必要",
    "ko": "유효한 로그인 Cookie 및 SAPISIDHASH 필요",
    "es": "requiere cookies válidas y SAPISIDHASH",
    "fr": "cookies de connexion et SAPISIDHASH requis",
    "de": "erfordert gültige Login-Cookies & SAPISIDHASH"
  },
  "需有效登录 Cookie 与 SNlM0e": {
    "en": "requires valid login cookies & SNlM0e",
    "ja": "有効なログイン Cookie と SNlM0e が必要",
    "ko": "유효한 로그인 Cookie 및 SNlM0e 필요",
    "es": "requiere cookies válidas y SNlM0e",
    "fr": "cookies de connexion et SNlM0e requis",
    "de": "erfordert gültige Login-Cookies & SNlM0e"
  },
  "需有效登录 Cookie 与 XSRF": {
    "en": "requires valid login cookies & XSRF",
    "ja": "有効なログイン Cookie と XSRF が必要",
    "ko": "유효한 로그인 Cookie 및 XSRF 필요",
    "es": "requiere cookies válidas y XSRF",
    "fr": "cookies de connexion et XSRF requis",
    "de": "erfordert gültige Login-Cookies & XSRF"
  },
  "非 Oxygen 270s 自动续传 (QK)": {
    "en": "Non-Oxygen 270s auto-resume (QK)"
  },
  "非交互模式或 JSON 输出下 `-r/--resume` 必须显式指定会话 ID、网页 URL 或分享短链。": {
    "en": "In non-interactive or JSON output mode, `-r/--resume` requires an explicit conversation ID, web URL, or share link.",
    "ja": "非対話モードまたは JSON 出力では、`-r/--resume` にセッション ID・Web URL・共有リンクの明示指定が必要です。",
    "ko": "비대화형 모드 또는 JSON 출력에서는 `-r/--resume`에 세션 ID, 웹 URL 또는 공유 링크를 명시해야 합니다.",
    "es": "En modo no interactivo o JSON, `-r/--resume` requiere un ID de sesión, URL web o enlace compartido explícito.",
    "fr": "En mode non interactif ou JSON, `-r/--resume` exige un ID de session, une URL web ou un lien partagé explicite.",
    "de": "Im nicht-interaktiven Modus oder bei JSON-Ausgabe erfordert `-r/--resume` eine explizite Sitzungs-ID, URL oder einen Share-Link."
  },
  "非监听模式：仅检查当前剪贴板，未命中直接退出": {
    "en": "No-watch mode: inspect current clipboard once and exit immediately if unmatched",
    "ja": "非監視モード: 現在のクリップボードを1回だけ確認し、未検出なら即終了",
    "ko": "비감시 모드: 현재 클립보드만 한 번 확인하고 일치 항목이 없으면 즉시 종료",
    "es": "Modo sin espera: comprobar el portapapeles actual una vez y salir si no coincide",
    "fr": "Mode sans écoute : vérifie le presse-papiers une seule fois et quitte sinon",
    "de": "Ohne Überwachung: Zwischenablage einmal prüfen und ohne Treffer sofort beenden"
  },
  "非破坏性合并写入本地配置文件（支持 opencode / codex，自动生成 .agx.bak 备份）": {
    "en": "Non-destructively merge into local client config (supports `opencode` / `codex`; creates `.agx.bak` backup)",
    "ja": "ローカル設定ファイルへ非破壊マージ書込（`opencode` / `codex` 対応、`.agx.bak` バックアップ自動作成）",
    "ko": "로컬 설정 파일에 비파괴 병합 쓰기 (`opencode` / `codex` 지원, `.agx.bak` 백업 자동 생성)",
    "es": "Fusionar sin sobrescribir en el archivo local (admite `opencode` / `codex`, crea copia `.agx.bak`)",
    "fr": "Fusion non destructive dans la config locale (`opencode` / `codex`, sauvegarde `.agx.bak` auto)",
    "de": "Nicht-destruktiv in lokale Konfiguration zusammenführen (`opencode` / `codex`, erstellt `.agx.bak`)"
  },
  "顶层不是 JSON 对象，已中止写入。": {
    "en": "Top-level JSON is not an object; write aborted."
  },
  "顶层不是 JSON 对象，已中止写入以保护原文件。": {
    "en": "Top-level JSON is not an object; write aborted to protect original file."
  },
  "额外允许的 Host 头域名（本机 *.ts.net 自动放行）": {
    "en": "Additional allowed `Host` header domains (local `*.ts.net` is allowed automatically)",
    "ja": "追加許可する `Host` ヘッダードメイン（自機の `*.ts.net` は自動許可）",
    "ko": "추가 허용할 `Host` 헤더 도메인 (로컬 `*.ts.net`은 자동 허용)",
    "es": "Dominios adicionales permitidos en `Host` (`*.ts.net` local se permite automáticamente)",
    "fr": "Domaines `Host` supplémentaires autorisés (`*.ts.net` local autorisé d'office)",
    "de": "Zusätzlich erlaubte `Host`-Header-Domains (lokales `*.ts.net` automatisch erlaubt)"
  },
  "默认 16 位十六进制 modeId（传 auto/clear 可清除）": {
    "en": "Default 16-hex `modeId` (pass `auto`/`clear` to clear)",
    "ja": "既定の16桁16進 `modeId`（`auto`/`clear` で解除）",
    "ko": "기본 16자리 16진수 `modeId` (`auto`/`clear`로 초기화)",
    "es": "`modeId` hexadecimal de 16 dígitos por defecto (`auto`/`clear` para borrar)",
    "fr": "`modeId` 16 hex par défaut (`auto`/`clear` pour effacer)",
    "de": "Standard-16-Hex-`modeId` (`auto`/`clear` zum Löschen)"
  },
  "默认 Agent featureMode": {
    "en": "Default Agent featureMode",
    "ja": "既定の Agent featureMode",
    "ko": "기본 Agent featureMode",
    "es": "Agent featureMode por defecto",
    "fr": "Agent featureMode par défaut",
    "de": "Standard-Agent-featureMode"
  },
  "默认 Agent 子模式 (auto / remy / janus / vesper / chat)": {
    "en": "Default Agent sub-mode (auto / remy / janus / vesper / chat)",
    "ja": "既定の Agent サブモード (auto / remy / janus / vesper / chat)",
    "ko": "기본 Agent 하위 모드 (auto / remy / janus / vesper / chat)",
    "es": "Submodo de Agent por defecto (auto / remy / janus / vesper / chat)",
    "fr": "Sous-mode Agent par défaut (auto / remy / janus / vesper / chat)",
    "de": "Standard-Agent-Untermodus (auto / remy / janus / vesper / chat)"
  },
  "默认 routingVariantId": {
    "en": "Default routingVariantId"
  },
  "默认传输模式": {
    "en": "Default transport channel",
    "ja": "既定の通信チャネル",
    "ko": "기본 전송 모드",
    "es": "Modo de transporte predeterminado",
    "fr": "Mode de transport par défaut",
    "de": "Standard-Transportmodus"
  },
  "默认回退模型": {
    "en": "Default fallback model",
    "ja": "既定のフォールバックモデル",
    "ko": "기본 폴백 모델",
    "es": "Modelo de respaldo por defecto",
    "fr": "Modèle de repli par défaut",
    "de": "Standard-Fallback-Modell"
  },
  "默认思考强度 (auto/low/medium/high/max)": {
    "en": "Default thinking effort (auto/low/medium/high/max)",
    "ja": "既定の思考強度 (auto/low/medium/high/max)",
    "ko": "기본 사고 강도 (auto/low/medium/high/max)",
    "es": "Intensidad de pensamiento por defecto (auto/low/medium/high/max)",
    "fr": "Intensité de réflexion par défaut (auto/low/medium/high/max)",
    "de": "Standard-Denkintensität (auto/low/medium/high/max)"
  },
  "默认模型代号(如 carbon/neon/hydrogen)、类别或 16 位 modeId": {
    "en": "Default model alias (e.g. `carbon`/`neon`/`hydrogen`), tier, or 16-hex `modeId`",
    "ja": "既定のモデル名（例: `carbon`/`neon`/`hydrogen`）、カテゴリ、または16桁 `modeId`",
    "ko": "기본 모델 별칭(예: `carbon`/`neon`/`hydrogen`), 등급 또는 16자리 `modeId`",
    "es": "Alias de modelo predeterminado (ej. `carbon`/`neon`/`hydrogen`), categoría o `modeId`",
    "fr": "Alias de modèle par défaut (ex. `carbon`/`neon`/`hydrogen`), catégorie ou `modeId`",
    "de": "Standard-Modellalias (z. B. `carbon`/`neon`/`hydrogen`), Kategorie oder 16-Hex-`modeId`"
  },
  "默认：展开思考树": {
    "en": "default: expanded thinking tree",
    "ja": "既定: 思考ツリーを展開",
    "ko": "기본: 사고 트리 펼침",
    "es": "por defecto: pensamiento expandido",
    "fr": "défaut : réflexion dépliée",
    "de": "Standard: Gedanken ausgeklappt"
  },
  "（交互模式下输入 /pick [编号] 可直接选中发送）": {
    "en": "(In interactive mode, type `/pick [index]` to select and send)",
    "ja": "（対話モードでは `/pick [番号]` で選択して送信できます）",
    "ko": "(대화형 모드에서 `/pick [번호]`를 입력해 바로 선택·전송 가능)",
    "es": "(En modo interactivo escribe `/pick [núm]` para elegir y enviar)",
    "fr": "(En mode interactif, tapez `/pick [n°]` pour choisir et envoyer)",
    "de": "(Im interaktiven Modus `/pick [Nr]` zum Auswählen & Senden eingeben)"
  },
  "（可嵌入任意现有 Caddyfile 站点块）": {
    "en": " (can be embedded inside any existing Caddyfile site block)",
    "ja": "（既存の任意の Caddyfile サイトブロック内に埋め込み可能）",
    "ko": " (기존 Caddyfile 사이트 블록 내부에 삽입 가능)",
    "es": " (puede integrarse en cualquier bloque de sitio Caddyfile existente)",
    "fr": " (intégrable dans n'importe quel bloc de site Caddyfile existant)",
    "de": " (kann in jeden bestehenden Caddyfile-Site-Block eingebettet werden)"
  },
  "（已从本机 Chrome 自动刷新过期 Cookie）": {
    "en": " (auto-refreshed expired cookies from local Chrome)",
    "ja": "（ローカル Chrome から期限切れ Cookie を自動更新済み）",
    "ko": " (로컬 Chrome에서 만료된 Cookie 자동 갱신됨)",
    "es": " (cookies caducadas actualizadas automáticamente desde Chrome local)",
    "fr": " (cookies expirés actualisés automatiquement depuis Chrome local)",
    "de": " (abgelaufene Cookies automatisch aus lokalem Chrome erneuert)"
  },
  "（当前会话受限于 readonly 只读安全策略）": {
    "en": " (current session is restricted by read-only security policy)",
    "ja": "（現在のセッションは readonly 読取専用ポリシーにより制限中）",
    "ko": " (현재 세션은 readonly 읽기 전용 보안 정책으로 제한됨)",
    "es": " (sesión actual restringida por política de solo lectura)",
    "fr": " (session actuelle limitée par la stratégie lecture seule)",
    "de": " (aktuelle Sitzung durch Read-Only-Sicherheitsrichtlinie beschränkt)"
  },
  "（提示：当前未登录、Cookie 已失效或该账号无权限，请重新运行 `agx login`）": {
    "en": " (Tip: Not logged in, cookies expired, or account lacks access; re-run `agx login`)",
    "ja": "（ヒント: 未ログイン・Cookie 期限切れ・権限不足の可能性があります。`agx login` を再実行してください）",
    "ko": " (팁: 미로그인, Cookie 만료 또는 계정 권한 없음; `agx login`을 다시 실행하세요)",
    "es": " (Consejo: Sin sesión, cookies caducadas o sin permisos; ejecuta `agx login`)",
    "fr": " (Astuce : Non connecté, cookies expirés ou accès refusé ; relancez `agx login`)",
    "de": " (Tipp: Nicht angemeldet, Cookies abgelaufen oder keine Berechtigung; `agx login` erneut ausführen)"
  },
  "（提示：触发额度/频控限制，可稍后重试或切换 `-m fast`）": {
    "en": " (Tip: Quota or rate limit reached; retry shortly or switch to `-m fast`)",
    "ja": "（ヒント: 利用枠またはレート制限に達しました。少し待つか `-m fast` に切り替えてください）",
    "ko": " (팁: 쿼터 또는 속도 제한 도달; 잠시 후 재시도하거나 `-m fast`로 전환하세요)",
    "es": " (Consejo: Límite de cuota o frecuencia alcanzado; reintenta luego o usa `-m fast`)",
    "fr": " (Astuce : Quota ou limite atteinte ; réessayez plus tard ou passez sur `-m fast`)",
    "de": " (Tipp: Kontingent- oder Ratenlimit erreicht; später erneut versuchen oder `-m fast` nutzen)"
  },
  "（请执行一次 `agx login` 自动连接本机 Chrome）": {
    "en": " (run `agx login` once to connect local Chrome)",
    "ja": "（一度 `agx login` を実行してローカル Chrome に接続してください）",
    "ko": " (`agx login`을 한 번 실행해 로컬 Chrome을 자동 연결하세요)",
    "es": " (ejecuta `agx login` una vez para conectar Chrome local)",
    "fr": " (exécutez `agx login` une fois pour connecter Chrome local)",
    "de": " (einmal `agx login` ausführen, um Chrome zu verbinden)"
  },
  "（追加 --show-secrets 查看完整隐藏路径与主密钥，或直接运行 `agx mcp-http token` 生成完整云端连接串）": {
    "en": " (add `--show-secrets` to reveal full secret path & master key, or run `agx mcp-http token` to mint a full cloud URL)",
    "ja": "（`--show-secrets` で完全な隠しパスとマスターキーを表示、または `agx mcp-http token` でクラウド接続 URL を生成）",
    "ko": " (`--show-secrets`로 전체 비밀 경로와 마스터 키를 확인하거나 `agx mcp-http token`으로 클라우드 연결 URL 생성)",
    "es": " (añade `--show-secrets` para ver ruta y clave completas, o ejecuta `agx mcp-http token`)",
    "fr": " (ajoutez `--show-secrets` pour voir chemin et clé maîtres, ou lancez `agx mcp-http token`)",
    "de": " (`--show-secrets` für vollständigen Pfad & Master-Key oder `agx mcp-http token` ausführen)"
  },
  "；如需拉取更早记录输入 /more 100": {
    "en": "; type `/more 100` to fetch earlier turns",
    "ja": "；さらに古い履歴は `/more 100` を入力",
    "ko": "; 이전 기록을 더 불러오려면 `/more 100` 입력",
    "es": "; escribe `/more 100` para cargar turnos anteriores",
    "fr": " ; tapez `/more 100` pour charger des tours plus anciens",
    "de": "; `/more 100` für ältere Runden eingeben"
  },
  "查看或切换界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）": {
    "en": "View or switch UI language (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ja": "UI 言語の表示・切替 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ko": "UI 언어 확인 또는 전환 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "es": "Ver o cambiar el idioma de la interfaz (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "fr": "Afficher ou changer la langue de l'interface (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "de": "UI-Sprache anzeigen oder wechseln (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)"
  },
  "查看或切换界面语言 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)": {
    "en": "View or switch UI language (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ja": "表示言語を確認・切り替え (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ko": "인터페이스 언어 확인 또는 전환 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "es": "Ver o cambiar idioma de la interfaz (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "fr": "Afficher ou changer la langue de l'interface (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "de": "Oberflächensprache anzeigen oder wechseln (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)"
  },
  "查看或切换界面语言（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）": {
    "en": "View or switch UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "表示言語を確認・切り替え（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）",
    "ko": "인터페이스 언어 확인 또는 전환 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "Ver o cambiar idioma de la interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "Afficher ou changer la langue de l'interface (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "Oberflächensprache anzeigen oder wechseln (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "/lang [语言]": {
    "en": "/lang [code]",
    "ja": "/lang [言語]",
    "ko": "/lang [언어]",
    "es": "/lang [idioma]",
    "fr": "/lang [langue]",
    "de": "/lang [Sprache]"
  },
  "/lang [代码]": {
    "en": "/lang [code]",
    "ja": "/lang [コード]",
    "ko": "/lang [코드]",
    "es": "/lang [código]",
    "fr": "/lang [code]",
    "de": "/lang [Code]"
  },
  "/lang [语言代码]": {
    "en": "/lang [code]",
    "ja": "/lang [言語コード]",
    "ko": "/lang [언어코드]",
    "es": "/lang [código]",
    "fr": "/lang [code]",
    "de": "/lang [Sprachcode]"
  },
  "/lang [code]             切换界面语言（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）": {
    "en": "/lang [code]             Switch UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "/lang [code]             表示言語を切り替え（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）",
    "ko": "/lang [code]             인터페이스 언어 전환 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "/lang [code]             Cambiar idioma de interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "/lang [code]             Changer la langue de l'interface (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "/lang [code]             Oberflächensprache wechseln (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "/lang [代码]             切换界面语言（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）": {
    "en": "/lang [code]             Switch UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "/lang [コード]           表示言語を切り替え（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）",
    "ko": "/lang [코드]             인터페이스 언어 전환 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "/lang [código]           Cambiar idioma de interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "/lang [code]             Changer la langue de l'interface (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "/lang [Code]             Oberflächensprache wechseln (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "界面语言": {
    "en": "UI Language",
    "ja": "表示言語",
    "ko": "인터페이스 언어",
    "es": "Idioma de interfaz",
    "fr": "Langue de l'interface",
    "de": "Oberflächensprache"
  },
  "界面语言设置": {
    "en": "UI Language Settings",
    "ja": "表示言語設定",
    "ko": "인터페이스 언어 설정",
    "es": "Ajustes de idioma",
    "fr": "Paramètres de langue",
    "de": "Spracheinstellungen"
  },
  "界面语言已切换": {
    "en": "UI Language Switched",
    "ja": "表示言語を切り替えました",
    "ko": "인터페이스 언어 전환됨",
    "es": "Idioma cambiado",
    "fr": "Langue modifiée",
    "de": "Sprache gewechselt"
  },
  "切换语言失败": {
    "en": "Failed to Switch Language",
    "ja": "言語の切替に失敗",
    "ko": "언어 전환 실패",
    "es": "Error al cambiar idioma",
    "fr": "Échec du changement de langue",
    "de": "Sprachwechsel fehlgeschlagen"
  },
  "切换界面语言失败": {
    "en": "Failed to Switch UI Language",
    "ja": "表示言語の切替に失敗",
    "ko": "인터페이스 언어 전환 실패",
    "es": "Error al cambiar idioma",
    "fr": "Échec du changement de langue",
    "de": "Sprachwechsel fehlgeschlagen"
  },
  "/language 的简写": {
    "en": "Shorthand for /language",
    "ja": "/language の短縮形",
    "ko": "/language 단축 명령",
    "es": "Abreviatura de /language",
    "fr": "Raccourci de /language",
    "de": "Kurzform für /language"
  },
  "/lang 的别名": {
    "en": "Alias for /lang",
    "ja": "/lang の別名",
    "ko": "/lang 별칭",
    "es": "Alias de /lang",
    "fr": "Alias de /lang",
    "de": "Alias für /lang"
  },
  "单次运行覆盖界面语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)": {
    "en": "Override UI language for this run (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "今回の実行のみ表示言語を上書き (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ko": "이번 실행에서만 인터페이스 언어 재정의 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "Sobrescribir idioma de interfaz en esta ejecución (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "Forcer la langue de l'interface pour cet appel (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "Oberflächensprache für diesen Aufruf überschreiben (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "覆盖本次运行的界面语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)": {
    "en": "Override UI language for this run (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "今回の実行の表示言語を上書き (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ko": "이번 실행의 인터페이스 언어 재정의 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "Sobrescribir idioma de interfaz para esta ejecución (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "Remplacer la langue de l'interface pour cet appel (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "Oberflächensprache für diesen Lauf überschreiben (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "界面语言 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)": {
    "en": "UI language (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ja": "表示言語 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ko": "인터페이스 언어 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "es": "Idioma de interfaz (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "fr": "Langue de l'interface (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "de": "Oberflächensprache (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)"
  },
  "--wait 剪贴板监听模式需要系统剪贴板工具（pbpaste / Get-Clipboard / wl-paste / xclip）；请改用 --chrome、--from-stdin 或 --file。": {
    "en": "--wait clipboard watch mode requires a system clipboard utility (pbpaste / Get-Clipboard / wl-paste / xclip); use --chrome, --from-stdin, or --file instead.",
    "ja": "--wait クリップボード監視にはシステムクリップボードツール (pbpaste / Get-Clipboard / wl-paste / xclip) が必要です。--chrome、--from-stdin、または --file を使用してください。",
    "ko": "--wait 클립보드 감시 모드에는 시스템 클립보드 도구(pbpaste / Get-Clipboard / wl-paste / xclip)가 필요합니다. 대신 --chrome, --from-stdin 또는 --file을 사용하세요.",
    "es": "El modo --wait requiere una herramienta de portapapeles del sistema (pbpaste / Get-Clipboard / wl-paste / xclip); use --chrome, --from-stdin o --file.",
    "fr": "Le mode --wait nécessite un utilitaire de presse-papiers système (pbpaste / Get-Clipboard / wl-paste / xclip) ; utilisez --chrome, --from-stdin ou --file.",
    "de": "Der --wait-Modus erfordert ein System-Zwischenablage-Tool (pbpaste / Get-Clipboard / wl-paste / xclip); verwenden Sie stattdessen --chrome, --from-stdin oder --file."
  },
  "/lang [代码]             查看或热切界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）": {
    "en": "/lang [code]             View or live-switch UI language (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ja": "/lang [code]             UI 言語の表示・即時切替 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ko": "/lang [code]             UI 언어 확인 또는 실시간 전환 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "es": "/lang [code]             Ver o cambiar idioma de interfaz (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "fr": "/lang [code]             Afficher ou changer la langue de l'interface (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "de": "/lang [code]             UI-Sprache anzeigen oder wechseln (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)"
  },
  "界面显示语言 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)": {
    "en": "UI display language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "UI 表示言語 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ko": "UI 표시 언어 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "Idioma de interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "Langue d'affichage (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "Anzeigesprache der Oberfläche (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "无效的 SVG 渲染模式，可选: auto / ansi / kitty / iterm2 / off": {
    "en": "Invalid SVG render mode. Options: auto / ansi / kitty / iterm2 / off",
    "ja": "無効な SVG 描画モードです。選択可能: auto / ansi / kitty / iterm2 / off",
    "ko": "잘못된 SVG 렌더링 모드입니다. 선택 가능: auto / ansi / kitty / iterm2 / off",
    "es": "Modo de renderizado SVG no válido. Opciones: auto / ansi / kitty / iterm2 / off",
    "fr": "Mode de rendu SVG invalide. Options : auto / ansi / kitty / iterm2 / off",
    "de": "Ungültiger SVG-Rendermodus. Optionen: auto / ansi / kitty / iterm2 / off"
  },
  "SVG 矢量图渲染": {
    "en": "SVG Vector Render",
    "ja": "SVG ベクター描画",
    "ko": "SVG 벡터 렌더링",
    "es": "Renderizado vectorial SVG",
    "fr": "Rendu vectoriel SVG",
    "de": "SVG-Vektorgrafik"
  },
  "Ctrl+C 中断": {
    "en": "Ctrl+C Abort",
    "ja": "Ctrl+C 中断",
    "ko": "Ctrl+C 중단",
    "es": "Ctrl+C Interrumpir",
    "fr": "Ctrl+C Interrompre",
    "de": "Ctrl+C Abbrechen"
  },
  "Ctrl+O 展开": {
    "en": "Ctrl+O Expand",
    "ja": "Ctrl+O 展開",
    "ko": "Ctrl+O 펼치기",
    "es": "Ctrl+O Expandir",
    "fr": "Ctrl+O Développer",
    "de": "Ctrl+O Ausklappen"
  },
  "Ctrl+O 展开思考": {
    "en": "Ctrl+O expand thoughts",
    "ja": "Ctrl+O 思考を展開",
    "ko": "Ctrl+O 사고 과정 펼치기",
    "es": "Ctrl+O expandir pensamiento",
    "fr": "Ctrl+O développer la réflexion",
    "de": "Ctrl+O Gedanken ausklappen"
  },
  "Esc 中断": {
    "en": "Esc Abort",
    "ja": "Esc 中断",
    "ko": "Esc 중단",
    "es": "Esc Interrumpir",
    "fr": "Esc Interrompre",
    "de": "Esc Abbrechen"
  },
  "Esc/Ctrl+C 中断": {
    "en": "Esc/Ctrl+C Abort",
    "ja": "Esc/Ctrl+C 中断",
    "ko": "Esc/Ctrl+C 중단",
    "es": "Esc/Ctrl+C Interrumpir",
    "fr": "Esc/Ctrl+C Interrompre",
    "de": "Esc/Ctrl+C Abbrechen"
  },
  "按 Esc 或 Ctrl+C 中断": {
    "en": "Press Esc or Ctrl+C to abort",
    "ja": "Esc または Ctrl+C で中断",
    "ko": "Esc 또는 Ctrl+C를 눌러 중단",
    "es": "Pulsa Esc o Ctrl+C para interrumpir",
    "fr": "Appuyez sur Esc ou Ctrl+C pour interrompre",
    "de": "Esc oder Strg+C zum Abbrechen"
  },
  "Gemini Web · Auto (网页自动路由) — Subagent 省配额转发": {
    "en": "Gemini Web · Auto (Web Auto Routing) — Quota-saving Subagent relay",
    "ja": "Gemini Web · Auto (自動ルーティング) — Subagent 省クォータ転送",
    "ko": "Gemini Web · Auto (자동 라우팅) — Subagent 쿼터 절약 전달",
    "es": "Gemini Web · Auto (Enrutamiento automático) — Reenvío Subagent ahorrador de cuota",
    "fr": "Gemini Web · Auto (Routage auto) — Relais Subagent économe en quota",
    "de": "Gemini Web · Auto (Auto-Routing) — Kontingentsparendes Subagent-Relay"
  },
  "Gemini Web · 关闭转发 — 恢复宿主模型直接回答": {
    "en": "Gemini Web · Disable Relay — Return to direct host model responses",
    "ja": "Gemini Web · 転送オフ — ホストモデルの直接応答に戻す",
    "ko": "Gemini Web · 전달 끄기 — 호스트 모델 직접 응답으로 복귀",
    "es": "Gemini Web · Desactivar reenvío — Volver al modelo anfitrión",
    "fr": "Gemini Web · Désactiver le relais — Revenir au modèle hôte",
    "de": "Gemini Web · Weiterleitung deaktivieren — Direktantwort durch Host-Modell"
  },
  "Gemini Web 模型选择器（Subagent 省配额转发）— 弹出单选菜单直选当前账号网页版 Gemini 模型，或在会话中途无损热切模型、绑定历史对话与关闭转发。": {
    "en": "Gemini Web Model Selector (Quota-saving Subagent relay) — Open an interactive picker for your account's Gemini Web models, live-switch mid-chat without losing context, bind history, or turn relay off.",
    "ja": "Gemini Web モデルセレクター（省クォータ Subagent 転送）— 単一選択メニューから Gemini Web モデルを選択、会話中の無損失モデル切替、履歴バインド、転送オフを実行します。",
    "ko": "Gemini Web 모델 선택기(쿼터 절약 Subagent 전달) — 현재 계정의 Gemini Web 모델을 메뉴에서 선택하고 대화 중 무손실 전환, 기록 연결 및 전달 해제를 수행합니다.",
    "es": "Selector de modelos Gemini Web (reenvío Subagent) — Menú interactivo para elegir modelos Gemini Web de tu cuenta, cambiar en vivo sin perder contexto o desactivar el reenvío.",
    "fr": "Sélecteur de modèles Gemini Web (relais Subagent) — Menu interactif des modèles Gemini Web du compte, changement à chaud sans perte de contexte ou désactivation.",
    "de": "Gemini-Web-Modellauswahl (Subagent-Relay) — Interaktives Menü für Gemini-Web-Modelle Ihres Kontos, nahtloser Modellwechsel im Gespräch oder Deaktivierung."
  },
  "Gemini Web 模型选择器（经轻量 Haiku Subagent 省配额转发）": {
    "en": "Gemini Web Model Selector (Quota-saving lightweight Haiku Subagent relay)",
    "ja": "Gemini Web モデルセレクター（軽量 Haiku Subagent 省クォータ転送）",
    "ko": "Gemini Web 모델 선택기 (경량 Haiku Subagent 쿼터 절약 전달)",
    "es": "Selector Gemini Web (reenvío ligero mediante Subagent Haiku)",
    "fr": "Sélecteur Gemini Web (relais léger via Subagent Haiku)",
    "de": "Gemini-Web-Modellauswahl (leichtgewichtiges Haiku-Subagent-Relay)"
  },
  "Vertex 网关:": {
    "en": "Vertex Gateway:",
    "ja": "Vertex ゲートウェイ:",
    "ko": "Vertex 게이트웨이:",
    "es": "Pasarela Vertex:",
    "fr": "Passerelle Vertex :",
    "de": "Vertex-Gateway:"
  },
  "[Shift+Tab 换effort · Ctrl+O 切换思考 · / 命令]": {
    "en": "[Shift+Tab cycle effort · Ctrl+O toggle thoughts · / commands]",
    "ja": "[Shift+Tab effort切替 · Ctrl+O 思考表示 · / コマンド]",
    "ko": "[Shift+Tab effort 전환 · Ctrl+O 사고 전환 · / 명령어]",
    "es": "[Shift+Tab cambiar effort · Ctrl+O alternar pensamiento · / comandos]",
    "fr": "[Shift+Tab changer effort · Ctrl+O basculer réflexion · / commandes]",
    "de": "[Umschalt+Tab Effort wechseln · Strg+O Gedanken · / Befehle]"
  },
  "[思考]": {
    "en": "[Thinking]",
    "ja": "[思考]",
    "ko": "[사고]",
    "es": "[Pensando]",
    "fr": "[Réflexion]",
    "de": "[Denken]"
  },
  "操作确认 · __AGX_CT__": {
    "en": "Action Confirmation · __AGX_CT__",
    "ja": "操作確認 · __AGX_CT__",
    "ko": "작업 확인 · __AGX_CT__",
    "es": "Confirmación · __AGX_CT__",
    "fr": "Confirmation · __AGX_CT__",
    "de": "Bestätigung · __AGX_CT__"
  },
  "操作确认卡片 · __AGX_CARD_T__": {
    "en": "Confirmation Card · __AGX_CARD_T__",
    "ja": "操作確認カード · __AGX_CARD_T__",
    "ko": "작업 확인 카드 · __AGX_CARD_T__",
    "es": "Tarjeta de confirmación · __AGX_CARD_T__",
    "fr": "Carte de confirmation · __AGX_CARD_T__",
    "de": "Bestätigungskarte · __AGX_CARD_T__"
  },
  "已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主当前模型直接回答（远端 c_xxx 会话记录已保留，随时可重新开启接续）。": {
    "en": "Gemini Web Subagent relay disabled; subsequent turns will be answered directly by the host model (remote c_xxx conversation is preserved and can be resumed anytime).",
    "ja": "Gemini Web Subagent 転送をオフにしました。以降はホストモデルが直接応答します（リモートの c_xxx 会話は保持されており、いつでも再開可能です）。",
    "ko": "Gemini Web Subagent 전달이 해제되어 이후 대화는 호스트 모델이 직접 응답합니다 (원격 c_xxx 대화는 보존되어 언제든 재개 가능합니다).",
    "es": "Reenvío Subagent de Gemini Web desactivado; el modelo anfitrión responderá directamente (la sesión remota c_xxx se conserva para reanudarla cuando quieras).",
    "fr": "Relais Subagent Gemini Web désactivé ; le modèle hôte répondra désormais directement (la session distante c_xxx est conservée).",
    "de": "Gemini-Web-Subagent-Relay deaktiviert; das Host-Modell antwortet wieder direkt (die entfernte c_xxx-Sitzung bleibt erhalten)."
  },
  "已关闭 Gemini Web Subagent 转发，后续对话恢复由宿主模型直接回答。": {
    "en": "Gemini Web Subagent relay disabled; subsequent turns will be answered directly by the host model.",
    "ja": "Gemini Web Subagent 転送をオフにしました。以降はホストモデルが直接応答します。",
    "ko": "Gemini Web Subagent 전달이 해제되어 이후 대화는 호스트 모델이 직접 응답합니다.",
    "es": "Reenvío Subagent de Gemini Web desactivado; el modelo anfitrión responderá directamente.",
    "fr": "Relais Subagent Gemini Web désactivé ; le modèle hôte répondra directement.",
    "de": "Gemini-Web-Subagent-Relay deaktiviert; das Host-Modell antwortet wieder direkt."
  },
  "会话状态:": {
    "en": "Session:",
    "ja": "セッション状態:",
    "ko": "세션 상태:",
    "es": "Estado de sesión:",
    "fr": "État de session :",
    "de": "Sitzungsstatus:"
  },
  "关闭 Gemini Web 转发（切回宿主模型）": {
    "en": "Disable Gemini Web relay (switch back to host model)",
    "ja": "Gemini Web 転送をオフ（ホストモデルに戻す）",
    "ko": "Gemini Web 전달 끄기 (호스트 모델로 복귀)",
    "es": "Desactivar reenvío Gemini Web (volver al modelo anfitrión)",
    "fr": "Désactiver le relais Gemini Web (revenir au modèle hôte)",
    "de": "Gemini-Web-Relay deaktivieren (zurück zum Host-Modell)"
  },
  "关闭 Gemini Web 转发（恢复宿主当前模型直答）": {
    "en": "Disable Gemini Web relay (restore direct host model responses)",
    "ja": "Gemini Web 転送をオフ（ホストモデルの直接応答に戻す）",
    "ko": "Gemini Web 전달 끄기 (호스트 모델 직접 응답 복원)",
    "es": "Desactivar reenvío Gemini Web (respuesta directa del modelo anfitrión)",
    "fr": "Désactiver le relais Gemini Web (réponse directe du modèle hôte)",
    "de": "Gemini-Web-Relay deaktivieren (Direktantwort des Host-Modells)"
  },
  "历史记录 #": {
    "en": "History #",
    "ja": "履歴 #",
    "ko": "기록 #",
    "es": "Historial #",
    "fr": "Historique #",
    "de": "Verlauf #"
  },
  "可选操作: __AGX_BTNS__  (Ctrl+P 或 /pick 选择)": {
    "en": "Actions: __AGX_BTNS__  (Ctrl+P or /pick to choose)",
    "ja": "選択可能な操作: __AGX_BTNS__  (Ctrl+P または /pick で選択)",
    "ko": "선택 가능한 작업: __AGX_BTNS__  (Ctrl+P 또는 /pick 선택)",
    "es": "Acciones: __AGX_BTNS__  (Ctrl+P o /pick para elegir)",
    "fr": "Actions : __AGX_BTNS__  (Ctrl+P ou /pick pour choisir)",
    "de": "Aktionen: __AGX_BTNS__  (Strg+P oder /pick zum Wählen)"
  },
  "外": {
    "en": "ext",
    "ja": "外",
    "ko": "외부",
    "es": "ext",
    "fr": "ext",
    "de": "ext"
  },
  "已中断": {
    "en": "Aborted",
    "ja": "中断済み",
    "ko": "중단됨",
    "es": "Interrumpido",
    "fr": "Interrompu",
    "de": "Abgebrochen"
  },
  "已选: __AGX_ANS__": {
    "en": "Selected: __AGX_ANS__",
    "ja": "選択済み: __AGX_ANS__",
    "ko": "선택됨: __AGX_ANS__",
    "es": "Seleccionado: __AGX_ANS__",
    "fr": "Sélectionné : __AGX_ANS__",
    "de": "Ausgewählt: __AGX_ANS__"
  },
  "强度": {
    "en": "Effort",
    "ja": "強度",
    "ko": "강도",
    "es": "Esfuerzo",
    "fr": "Effort",
    "de": "Stufe"
  },
  "思考": {
    "en": "Thoughts",
    "ja": "思考",
    "ko": "사고",
    "es": "Pensamiento",
    "fr": "Réflexion",
    "de": "Gedanken"
  },
  "排版:": {
    "en": "Markdown:",
    "ja": "表示形式:",
    "ko": "서식:",
    "es": "Formato:",
    "fr": "Format :",
    "de": "Format:"
  },
  "推荐后续方向 · __AGX_ELIC_M__": {
    "en": "Suggested Follow-ups · __AGX_ELIC_M__",
    "ja": "推奨フォローアップ · __AGX_ELIC_M__",
    "ko": "추천 후속 질문 · __AGX_ELIC_M__",
    "es": "Siguientes pasos sugeridos · __AGX_ELIC_M__",
    "fr": "Suites suggérées · __AGX_ELIC_M__",
    "de": "Vorgeschlagene Folgefragen · __AGX_ELIC_M__"
  },
  "滚历史": {
    "en": "Scroll",
    "ja": "履歴スクロール",
    "ko": "기록 스크롤",
    "es": "Desplazar",
    "fr": "Défiler",
    "de": "Scrollen"
  },
  "网关": {
    "en": "Gateway",
    "ja": "ゲートウェイ",
    "ko": "게이트웨이",
    "es": "Pasarela",
    "fr": "Passerelle",
    "de": "Gateway"
  },
  "翻输入": {
    "en": "Prev/Next",
    "ja": "入力履歴",
    "ko": "입력 기록",
    "es": "Ant/Sig",
    "fr": "Préc/Suiv",
    "de": "Eingabeverlauf"
  },
  "退出": {
    "en": "Quit",
    "ja": "終了",
    "ko": "종료",
    "es": "Salir",
    "fr": "Quitter",
    "de": "Beenden"
  },
  "选择当前对话要使用的 Gemini 网页版模型（经轻量 flash_lite Subagent 转发，不耗主模型轮询配额）：": {
    "en": "Select the Gemini Web model for this conversation (forwarded via lightweight flash_lite Subagent without burning primary model polling quota):",
    "ja": "この会話で使用する Gemini Web モデルを選択してください（軽量 flash_lite Subagent 経由で転送し、メインモデルのポーリング枠を消費しません）：",
    "ko": "현재 대화에 사용할 Gemini Web 모델을 선택하세요 (경량 flash_lite Subagent로 전달하여 주 모델 폴링 쿼터를 소모하지 않음):",
    "es": "Selecciona el modelo de Gemini Web para esta conversación (reenviado vía Subagent flash_lite sin consumir cuota del modelo principal):",
    "fr": "Sélectionnez le modèle Gemini Web pour cette conversation (relayé via Subagent flash_lite sans consommer le quota principal) :",
    "de": "Wählen Sie das Gemini-Web-Modell für dieses Gespräch (über leichtgewichtiges flash_lite-Subagent ohne Hauptkontingent-Verbrauch):"
  },
  "选择面板": {
    "en": "Picker",
    "ja": "選択パネル",
    "ko": "선택 패널",
    "es": "Selector",
    "fr": "Sélecteur",
    "de": "Auswahl"
  },
  "通道:": {
    "en": "Transport:",
    "ja": "通信方式:",
    "ko": "전송:",
    "es": "Transporte:",
    "fr": "Transport :",
    "de": "Transport:"
  }
}

TEMPLATE_CATALOG: dict[str, dict[str, str]] = {
  "# 1. 挂载隐藏 MCP 子路径到 127.0.0.1:{0}（与其他本地服务零端口冲突）:": {
    "en": "# 1. Mount secret MCP subpath to 127.0.0.1:{0} (zero port conflicts with other local services):",
    "ja": "# 1. 隠し MCP サブパスを 127.0.0.1:{0} にマウント（他サービスとのポート競合なし）:",
    "ko": "# 1. 비밀 MCP 하위 경로를 127.0.0.1:{0}에 마운트 (다른 로컬 서비스와 포트 충돌 없음):",
    "es": "# 1. Montar subruta MCP oculta en 127.0.0.1:{0} (sin conflicto de puertos):",
    "fr": "# 1. Monter le sous-chemin MCP secret sur 127.0.0.1:{0} (zéro conflit de port) :",
    "de": "# 1. Geheimen MCP-Unterpfad auf 127.0.0.1:{0} einbinden (keine Portkonflikte):"
  },
  "# 2. 可选：将根路径 / 指向已配置的本地反向代理 ({0}):": {
    "en": "# 2. Optional: point root path `/` to your configured local reverse proxy ({0}):",
    "ja": "# 2. 任意：ルートパス `/` を設定済みのローカルリバースプロキシ ({0}) に向ける:",
    "ko": "# 2. 선택: 루트 경로 `/`를 구성된 로컬 리버스 프록시({0})로 연결:",
    "es": "# 2. Opcional: apuntar la ruta raíz `/` al proxy inverso local configurado ({0}):",
    "fr": "# 2. Optionnel : pointer la racine `/` vers le reverse-proxy local configuré ({0}) :",
    "de": "# 2. Optional: Wurzelpfad `/` auf den lokalen Reverse-Proxy ({0}) richten:"
  },
  "# Gemini 会话归档{0}": {
    "en": "# Gemini Conversation Archive{0}",
    "ja": "# Gemini 会話アーカイブ{0}",
    "ko": "# Gemini 대화 아카이브{0}",
    "es": "# Archivo de conversación Gemini{0}",
    "fr": "# Archive de conversation Gemini{0}",
    "de": "# Gemini-Konversationsarchiv{0}"
  },
  "# 将此无缓冲路由块加入你的 Caddyfile{0}": {
    "en": "# Add this unbuffered route block to your Caddyfile{0}",
    "ja": "# この非バッファ型ルートブロックを Caddyfile に追加{0}",
    "ko": "# 이 비버퍼링 라우팅 블록을 Caddyfile에 추가{0}",
    "es": "# Añade este bloque de ruta sin búfer a tu Caddyfile{0}",
    "fr": "# Ajoutez ce bloc de routage sans tampon à votre Caddyfile{0}",
    "de": "# Diesen ungepufferten Routing-Block in Ihr Caddyfile einfügen{0}"
  },
  "## 第 {0} 轮": {
    "en": "## Turn {0}",
    "ja": "## ターン {0}",
    "ko": "## {0}번째 턴",
    "es": "## Turno {0}",
    "fr": "## Tour {0}",
    "de": "## Runde {0}"
  },
  "({0} · Ctrl+O 展开)": {
    "en": "({0} · Ctrl+O expand)",
    "ja": "({0} · Ctrl+O 展開)",
    "ko": "({0} · Ctrl+O 펼치기)",
    "es": "({0} · Ctrl+O expandir)",
    "fr": "({0} · Ctrl+O déplier)",
    "de": "({0} · Ctrl+O ausklappen)"
  },
  "({0}s · Esc/Ctrl+C 中断)": {
    "en": "({0}s · Esc/Ctrl+C interrupt)",
    "ja": "({0}s · Esc/Ctrl+C 中断)",
    "ko": "({0}s · Esc/Ctrl+C 중단)",
    "es": "({0}s · Esc/Ctrl+C interrumpir)",
    "fr": "({0}s · Échap/Ctrl+C interrompre)",
    "de": "({0}s · Esc/Ctrl+C abbrechen)"
  },
  "(原文件已备份至 {0})": {
    "en": "(original backed up to {0})",
    "ja": "(元ファイルを {0} にバックアップ済み)",
    "ko": "(원본 파일이 {0}에 백업됨)",
    "es": "(archivo original respaldado en {0})",
    "fr": "(fichier original sauvegardé sous {0})",
    "de": "(Originaldatei gesichert unter {0})"
  },
  " (原文件已备份至 {0})": {
    "en": " (original backed up to {0})",
    "ja": " (元ファイルを {0} にバックアップ済み)",
    "ko": " (원본 파일이 {0}에 백업됨)",
    "es": " (archivo original respaldado en {0})",
    "fr": " (fichier original sauvegardé sous {0})",
    "de": " (Originaldatei gesichert unter {0})"
  },
  "(还有更多会话，nextPageToken={0})": {
    "en": "(more conversations available, nextPageToken={0})",
    "ja": "(さらにセッションあり、nextPageToken={0})",
    "ko": "(더 많은 세션 있음, nextPageToken={0})",
    "es": "(hay más sesiones, nextPageToken={0})",
    "fr": "(plus de sessions disponibles, nextPageToken={0})",
    "de": "(weitere Sitzungen vorhanden, nextPageToken={0})"
  },
  "-d '{\"model\":\"{0}\",\"max_tokens\":4096,\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"你好\"}]} '": {
    "en": "-d '{\"model\":\"{0}\",\"max_tokens\":4096,\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"Hello\"}]} '"
  },
  "-d '{\"model\":\"{0}\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"你好，用一句话介绍自己\"}]} '": {
    "en": "-d '{\"model\":\"{0}\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"Hello, introduce yourself in one sentence\"}]} '"
  },
  "... (共 {0} 字符，已截断；可用 agx_conversation_read 或调大 max_text_chars 查看)": {
    "en": "... ({0} chars total, truncated; use `agx_conversation_read` or increase `max_text_chars` to view all)",
    "ja": "... (計 {0} 文字・省略表示。全文は `agx_conversation_read` または `max_text_chars` 拡大で確認)",
    "ko": "... (총 {0}자, 잘림; 전체 보기는 `agx_conversation_read` 또는 `max_text_chars` 증가)",
    "es": "... ({0} caracteres en total, truncado; usa `agx_conversation_read` o aumenta `max_text_chars`)",
    "fr": "... ({0} caractères au total, tronqué ; utilisez `agx_conversation_read` ou augmentez `max_text_chars`)",
    "de": "... ({0} Zeichen gesamt, gekürzt; mit `agx_conversation_read` oder höherem `max_text_chars` abrufen)"
  },
  "... (共 {0} 行)": {
    "en": "... ({0} lines total)",
    "ja": "... (全 {0} 行)",
    "ko": "... (총 {0}줄)",
    "es": "... ({0} líneas en total)",
    "fr": "... ({0} lignes au total)",
    "de": "... ({0} Zeilen gesamt)"
  },
  "... (共 {0} 行，已截断预览)": {
    "en": "... ({0} lines total, preview truncated)",
    "ja": "... (全 {0} 行、プレビュー省略)",
    "ko": "... (총 {0}줄, 미리보기 생략됨)",
    "es": "... ({0} líneas, vista previa truncada)",
    "fr": "... ({0} lignes, aperçu tronqué)",
    "de": "... ({0} Zeilen gesamt, Vorschau gekürzt)"
  },
  "... (完整命令共 {0} 行，上方对话区可滚动查看全部)": {
    "en": "... ({0} lines in full command; scroll up in transcript to inspect all)",
    "ja": "... (コマンド全 {0} 行、上部の会話欄をスクロールして全文確認可能)",
    "ko": "... (전체 명령 총 {0}줄, 위 대화창을 스크롤해 전체 확인 가능)",
    "es": "... (comando completo de {0} líneas; desplaza arriba para ver todo)",
    "fr": "... (commande complète sur {0} lignes ; défilez vers le haut pour tout voir)",
    "de": "... (vollständiger Befehl umfasst {0} Zeilen; oben scrollen für Gesamtansicht)"
  },
  "3. If `$ARGUMENTS` is empty, confirm in one line: `✦ 已切换至 {0}（轻量 Haiku Subagent 转发已开启）。`": {
    "en": "3. If `$ARGUMENTS` is empty, confirm in one line: `✦ Switched to {0} (lightweight Haiku Subagent relay enabled).`"
  },
  "4. If the user included a trailing prompt after `/{0}`, immediately delegate that prompt to `invoke_subagent(TypeName=\"gemini-web\", Model=\"flash_lite\", Role=\"Gemini Web 转发子代理\", Prompt=...)` (or `send_message` to existing `subagent_id` if shown in `[Gemini Web Selector Context]`) with `host_session_key`, and present Gemini Web's reply verbatim.": {
    "en": "4. If the user included a trailing prompt after `/{0}`, immediately delegate that prompt to `invoke_subagent(TypeName=\"gemini-web\", Model=\"flash_lite\", Role=\"Gemini Web Relay Subagent\", Prompt=...)` (or `send_message` to existing `subagent_id` if shown in `[Gemini Web Selector Context]`) with `host_session_key`, and present Gemini Web's reply verbatim."
  },
  "@file 仅支持文本文件，检测到二进制内容: {0}": {
    "en": "`@file` only supports text files; binary content detected: {0}",
    "ja": "`@file` はテキストファイルのみ対応しています（バイナリを検出）: {0}",
    "ko": "`@file`은 텍스트 파일만 지원합니다 (바이너리 감지됨): {0}",
    "es": "`@file` solo admite archivos de texto; se detectó contenido binario: {0}",
    "fr": "`@file` n'accepte que les fichiers texte ; contenu binaire détecté : {0}",
    "de": "`@file` unterstützt nur Textdateien; Binärinhalt erkannt: {0}"
  },
  "@file 文件过大 ({0} 字节，上限 {1} 字节): {2}": {
    "en": "`@file` exceeds size limit ({0} bytes, max {1} bytes): {2}",
    "ja": "`@file` のサイズ上限超過 ({0} バイト、上限 {1} バイト): {2}",
    "ko": "`@file` 파일 크기 초과 ({0}바이트, 상한 {1}바이트): {2}",
    "es": "`@file` demasiado grande ({0} bytes, límite {1} bytes): {2}",
    "fr": "Fichier `@file` trop volumineux ({0} octets, max {1} octets) : {2}",
    "de": "`@file`-Datei zu groß ({0} Bytes, Limit {1} Bytes): {2}"
  },
  "@file 累计附件体积超限（上限 {0} 字节）: {1}": {
    "en": "Total `@file` attachments exceed size limit (max {0} bytes): {1}",
    "ja": "`@file` 添付の合計サイズが上限を超えました（上限 {0} バイト）: {1}",
    "ko": "`@file` 누적 첨부 용량 초과 (상한 {0}바이트): {1}",
    "es": "El tamaño total de adjuntos `@file` supera el límite ({0} bytes): {1}",
    "fr": "Taille cumulée des pièces jointes `@file` dépassée (max {0} octets) : {1}",
    "de": "Gesamtgröße der `@file`-Anhänge überschreitet Limit (max. {0} Bytes): {1}"
  },
  "API Key 数量:       共 {0} 个（已启用 {1} 个）": {
    "en": "API Keys:              {0} total ({1} active)",
    "ja": "API キー数:            計 {0} 個（有効 {1} 個）",
    "ko": "API Key 개수:          총 {0}개 (활성 {1}개)",
    "es": "Claves API:            {0} en total ({1} activas)",
    "fr": "Clés API :             {0} au total ({1} actives)",
    "de": "API-Keys:              {0} gesamt ({1} aktiv)"
  },
  "Agent 子模式 -> {0}": {
    "en": "Agent sub-mode -> {0}",
    "ja": "Agent サブモード -> {0}",
    "ko": "Agent 하위 모드 -> {0}",
    "es": "Submodo de Agent -> {0}",
    "fr": "Sous-mode Agent -> {0}",
    "de": "Agent-Untermodus -> {0}"
  },
  "Agent 子模式切换为: {0}": {
    "en": "Agent sub-mode switched to: {0}",
    "ja": "Agent サブモードを切り替えました: {0}",
    "ko": "Agent 하위 모드 전환됨: {0}",
    "es": "Submodo de Agent cambiado a: {0}",
    "fr": "Sous-mode Agent basculé sur : {0}",
    "de": "Agent-Untermodus gewechselt zu: {0}"
  },
  "Anthropic Base URL: {0}  (Claude Code `/model` 切换)": {
    "en": "Anthropic Base URL: {0}  (Claude Code `/model` selector)",
    "ja": "Anthropic Base URL: {0}  (Claude Code `/model` 切替)",
    "ko": "Anthropic Base URL: {0}  (Claude Code `/model` 전환)",
    "es": "Anthropic Base URL: {0}  (selector `/model` de Claude Code)",
    "fr": "Anthropic Base URL : {0}  (sélecteur `/model` Claude Code)",
    "de": "Anthropic Base URL: {0}  (Claude Code `/model`-Auswahl)"
  },
  "Antigravity 插件 (`{0}`): {1} (本地模板: {2})": {
    "en": "Antigravity plugin (`{0}`): {1} (local staging: {2})",
    "ja": "Antigravity プラグイン (`{0}`): {1} (ローカル雛形: {2})",
    "ko": "Antigravity 플러그인 (`{0}`): {1} (로컬 템플릿: {2})",
    "es": "Plugin Antigravity (`{0}`): {1} (plantilla local: {2})",
    "fr": "Extension Antigravity (`{0}`) : {1} (modèle local : {2})",
    "de": "Antigravity-Plugin (`{0}`): {1} (lokale Vorlage: {2})"
  },
  "Claude Code 安装失败: {0}": {
    "en": "Claude Code install failed: {0}",
    "ja": "Claude Code への導入失敗: {0}",
    "ko": "Claude Code 설치 실패: {0}",
    "es": "Error de instalación en Claude Code: {0}",
    "fr": "Échec d'installation Claude Code : {0}",
    "de": "Claude-Code-Installation fehlgeschlagen: {0}"
  },
  "Cookie 文件: {0} ({1})": {
    "en": "Cookie file: {0} ({1})",
    "ja": "Cookie ファイル: {0} ({1})",
    "ko": "Cookie 파일: {0} ({1})",
    "es": "Archivo Cookie: {0} ({1})",
    "fr": "Fichier Cookie : {0} ({1})",
    "de": "Cookie-Datei: {0} ({1})"
  },
  "Cookie 状态: 共 {0} 个键 | 核心登录={1} | WebChannel签名={2}": {
    "en": "Cookie status: {0} keys | core auth={1} | WebChannel signing={2}",
    "ja": "Cookie 状態: 計 {0} キー | コア認証={1} | WebChannel 署名={2}",
    "ko": "Cookie 상태: 총 {0}개 키 | 핵심 인증={1} | WebChannel 서명={2}",
    "es": "Estado Cookie: {0} claves | sesión base={1} | firma WebChannel={2}",
    "fr": "État Cookie : {0} clés | auth de base={1} | signature WebChannel={2}",
    "de": "Cookie-Status: {0} Schlüssel | Kern-Login={1} | WebChannel-Signatur={2}"
  },
  "GW:{0}(外)": {
    "en": "GW:{0}(ext)",
    "ja": "GW:{0}(外)",
    "ko": "GW:{0}(외부)",
    "es": "GW:{0}(ext)",
    "fr": "GW:{0}(ext)",
    "de": "GW:{0}(ext)"
  },
  " ● GW:{0}(外) ": {
    "en": " ● GW:{0}(ext) ",
    "ja": " ● GW:{0}(外) ",
    "ko": " ● GW:{0}(외부) ",
    "es": " ● GW:{0}(ext) ",
    "fr": " ● GW:{0}(ext) ",
    "de": " ● GW:{0}(ext) "
  },
  "Gemini Web · {0} ({1}) — 切换当前会话走轻量 Subagent 省配额转发": {
    "en": "Gemini Web · {0} ({1}) — Switch current chat to lightweight Subagent quota-saving relay",
    "ja": "Gemini Web · {0} ({1}) — 現在の会話を軽量 Subagent 省枠転送に切り替え",
    "ko": "Gemini Web · {0} ({1}) — 현재 대화를 경량 Subagent 쿼터 절약 전달로 전환",
    "es": "Gemini Web · {0} ({1}) — Cambiar sesión actual al reenvío Subagent ligero",
    "fr": "Gemini Web · {0} ({1}) — Basculer la session sur le relais Subagent léger",
    "de": "Gemini Web · {0} ({1}) — Aktuelle Sitzung auf kontingentsparendes Subagent-Relay umschalten"
  },
  "Gemini 网页历史会话 ({0}/{1} 条)": {
    "en": "Gemini Web Conversations ({0}/{1})",
    "ja": "Gemini Web 履歴セッション ({0}/{1} 件)",
    "ko": "Gemini 웹 대화 기록 ({0}/{1}개)",
    "es": "Conversaciones de Gemini Web ({0}/{1})",
    "fr": "Conversations Gemini Web ({0}/{1})",
    "de": "Gemini-Web-Sitzungen ({0}/{1})"
  },
  "Gemini 网页历史会话 ({0}/{1} 条) · 过滤: {2}": {
    "en": "Gemini Web Conversations ({0}/{1}) · filter: {2}",
    "ja": "Gemini Web 履歴セッション ({0}/{1} 件) · フィルタ: {2}",
    "ko": "Gemini 웹 대화 기록 ({0}/{1}개) · 필터: {2}",
    "es": "Conversaciones de Gemini Web ({0}/{1}) · filtro: {2}",
    "fr": "Conversations Gemini Web ({0}/{1}) · filtre : {2}",
    "de": "Gemini-Web-Sitzungen ({0}/{1}) · Filter: {2}"
  },
  "HTTP 状态: {0}": {
    "en": "HTTP status: {0}",
    "ja": "HTTP ステータス: {0}",
    "ko": "HTTP 상태: {0}",
    "es": "Estado HTTP: {0}",
    "fr": "Statut HTTP : {0}",
    "de": "HTTP-Status: {0}"
  },
  "Markdown 排版 -> {0}": {
    "en": "Markdown mode -> {0}",
    "ja": "Markdown 整形 -> {0}",
    "ko": "Markdown 포맷 -> {0}",
    "es": "Formato Markdown -> {0}",
    "fr": "Mode Markdown -> {0}",
    "de": "Markdown-Modus -> {0}"
  },
  "Markdown 排版模式: {0}": {
    "en": "Markdown formatting mode: {0}",
    "ja": "Markdown 整形モード: {0}",
    "ko": "Markdown 포맷 모드: {0}",
    "es": "Modo de formato Markdown: {0}",
    "fr": "Mode de formatage Markdown : {0}",
    "de": "Markdown-Formatierungsmodus: {0}"
  },
  "OpenAI Base URL:    {0}  (Cursor / Cherry Studio / OpenCode / Codex 模型选择器)": {
    "en": "OpenAI Base URL:    {0}  (Cursor / Cherry Studio / OpenCode / Codex model picker)",
    "ja": "OpenAI Base URL:    {0}  (Cursor / Cherry Studio / OpenCode / Codex モデルセレクタ)",
    "ko": "OpenAI Base URL:    {0}  (Cursor / Cherry Studio / OpenCode / Codex 모델 선택기)",
    "es": "OpenAI Base URL:    {0}  (selector de modelos en Cursor / Cherry Studio / OpenCode / Codex)",
    "fr": "OpenAI Base URL :   {0}  (sélecteur Cursor / Cherry Studio / OpenCode / Codex)",
    "de": "OpenAI Base URL:    {0}  (Cursor / Cherry Studio / OpenCode / Codex Modellauswahl)"
  },
  "PID {0} 对应的进程并非 agx 网关（可能 PID 已被系统复用），已安全清理过期 PID 文件。": {
    "en": "Process PID {0} is not an agx gateway (PID likely recycled by OS); safely cleaned up stale PID file."
  },
  "PID {0} 已不存在，已清理过期 PID 文件。": {
    "en": "PID {0} no longer exists; cleaned up stale PID file."
  },
  "Thinking: {0}… ({1}s · Ctrl+C 中断)": {
    "en": "Thinking: {0}… ({1}s · Ctrl+C interrupt)",
    "ja": "Thinking: {0}… ({1}s · Ctrl+C 中断)",
    "ko": "Thinking: {0}… ({1}s · Ctrl+C 중단)",
    "es": "Thinking: {0}… ({1}s · Ctrl+C interrumpir)",
    "fr": "Thinking: {0}… ({1}s · Ctrl+C interrompre)",
    "de": "Thinking: {0}… ({1}s · Ctrl+C abbrechen)"
  },
  "Thinking: {0}… ({1}s · Ctrl+O 展开)": {
    "en": "Thinking: {0}… ({1}s · Ctrl+O expand)",
    "ja": "Thinking: {0}… ({1}s · Ctrl+O 展開)",
    "ko": "Thinking: {0}… ({1}s · Ctrl+O 펼치기)",
    "es": "Thinking: {0}… ({1}s · Ctrl+O expandir)",
    "fr": "Thinking: {0}… ({1}s · Ctrl+O déplier)",
    "de": "Thinking: {0}… ({1}s · Ctrl+O ausklappen)"
  },
  "Thinking… ({0}s · Ctrl+C 中断)": {
    "en": "Thinking… ({0}s · Ctrl+C interrupt)",
    "ja": "Thinking… ({0}s · Ctrl+C 中断)",
    "ko": "Thinking… ({0}s · Ctrl+C 중단)",
    "es": "Thinking… ({0}s · Ctrl+C interrumpir)",
    "fr": "Thinking… ({0}s · Ctrl+C interrompre)",
    "de": "Thinking… ({0}s · Ctrl+C abbrechen)"
  },
  "Thought for {0}s (Ctrl+O 展开思考)": {
    "en": "Thought for {0}s (Ctrl+O to expand)",
    "ja": "Thought for {0}s (Ctrl+O で思考を展開)",
    "ko": "Thought for {0}s (Ctrl+O로 사고 펼치기)",
    "es": "Thought for {0}s (Ctrl+O para expandir)",
    "fr": "Thought for {0}s (Ctrl+O pour déplier)",
    "de": "Thought for {0}s (Ctrl+O zum Ausklappen)"
  },
  "Thought for {0}s ({1} · Ctrl+O 展开思考)": {
    "en": "Thought for {0}s ({1} · Ctrl+O to expand)",
    "ja": "Thought for {0}s ({1} · Ctrl+O で思考を展開)",
    "ko": "Thought for {0}s ({1} · Ctrl+O로 사고 펼치기)",
    "es": "Thought for {0}s ({1} · Ctrl+O para expandir)",
    "fr": "Thought for {0}s ({1} · Ctrl+O pour déplier)",
    "de": "Thought for {0}s ({1} · Ctrl+O zum Ausklappen)"
  },
  "Vertex AI 兼容网关 · {0}": {
    "en": "Vertex AI-Compatible Gateway · {0}",
    "ja": "Vertex AI 互換ゲートウェイ · {0}",
    "ko": "Vertex AI 호환 게이트웨이 · {0}",
    "es": "Pasarela compatible Vertex AI · {0}",
    "fr": "Passerelle compatible Vertex AI · {0}",
    "de": "Vertex-AI-kompatibles Gateway · {0}"
  },
  "Vertex AI 兼容网关{0} ({1})": {
    "en": "Vertex AI-Compatible Gateway{0} ({1})",
    "ja": "Vertex AI 互換ゲートウェイ{0} ({1})",
    "ko": "Vertex AI 호환 게이트웨이{0} ({1})",
    "es": "Pasarela compatible Vertex AI{0} ({1})",
    "fr": "Passerelle compatible Vertex AI{0} ({1})",
    "de": "Vertex-AI-kompatibles Gateway{0} ({1})"
  },
  "Vertex AI 兼容网关已在后台启动 (PID={0})": {
    "en": "Vertex AI-compatible gateway started in background (PID={0})",
    "ja": "Vertex AI 互換ゲートウェイをバックグラウンドで起動しました (PID={0})",
    "ko": "Vertex AI 호환 게이트웨이가 백그라운드에서 시작되었습니다 (PID={0})",
    "es": "Pasarela compatible con Vertex AI iniciada en segundo plano (PID={0})",
    "fr": "Passerelle compatible Vertex AI démarrée en arrière-plan (PID={0})",
    "de": "Vertex-AI-kompatibles Gateway im Hintergrund gestartet (PID={0})"
  },
  "Vertex AI 兼容网关已在运行中 ({0})": {
    "en": "Vertex AI-compatible gateway is already running ({0})",
    "ja": "Vertex AI 互換ゲートウェイは既に稼働中です ({0})",
    "ko": "Vertex AI 호환 게이트웨이가 이미 실행 중입니다 ({0})",
    "es": "La pasarela compatible con Vertex AI ya está en ejecución ({0})",
    "fr": "La passerelle compatible Vertex AI est déjà active ({0})",
    "de": "Vertex-AI-kompatibles Gateway läuft bereits ({0})"
  },
  "Vertex AI 网关 API Keys (共 {0} 个)": {
    "en": "Vertex AI Gateway API Keys ({0} total)",
    "ja": "Vertex AI ゲートウェイ API キー (計 {0} 個)",
    "ko": "Vertex AI 게이트웨이 API Keys (총 {0}개)",
    "es": "Claves API de pasarela Vertex AI ({0} en total)",
    "fr": "Clés API de la passerelle Vertex AI ({0} au total)",
    "de": "Vertex-AI-Gateway-API-Keys ({0} gesamt)"
  },
  "Vertex AI 调用代码 ({0})": {
    "en": "Vertex AI Code Snippets ({0})",
    "ja": "Vertex AI 呼び出しコード ({0})",
    "ko": "Vertex AI 호출 코드 ({0})",
    "es": "Código de llamada Vertex AI ({0})",
    "fr": "Exemples d'appel Vertex AI ({0})",
    "de": "Vertex-AI-Aufrufbeispiele ({0})"
  },
  "Vertex GW :{0} (外部)": {
    "en": "Vertex GW :{0} (external)",
    "ja": "Vertex GW :{0} (外部)",
    "ko": "Vertex GW :{0} (외부)",
    "es": "Vertex GW :{0} (externo)",
    "fr": "Vertex GW :{0} (externe)",
    "de": "Vertex GW :{0} (extern)"
  },
  " ● Vertex GW :{0} (外部) ": {
    "en": " ● Vertex GW :{0} (external) ",
    "ja": " ● Vertex GW :{0} (外部) ",
    "ko": " ● Vertex GW :{0} (외부) ",
    "es": " ● Vertex GW :{0} (externo) ",
    "fr": " ● Vertex GW :{0} (externe) ",
    "de": " ● Vertex GW :{0} (extern) "
  },
  "Vertex 网关: {0} (请求数={1})": {
    "en": "Vertex Gateway: {0} (requests={1})",
    "ja": "Vertex ゲートウェイ: {0} (リクエスト数={1})",
    "ko": "Vertex 게이트웨이: {0} (요청 수={1})",
    "es": "Pasarela Vertex: {0} (peticiones={1})",
    "fr": "Passerelle Vertex : {0} (requêtes={1})",
    "de": "Vertex-Gateway: {0} (Anfragen={1})"
  },
  "Vertex 网关{0} -> {1}": {
    "en": "Vertex gateway{0} -> {1}",
    "ja": "Vertex ゲートウェイ{0} -> {1}",
    "ko": "Vertex 게이트웨이{0} -> {1}",
    "es": "Pasarela Vertex{0} -> {1}",
    "fr": "Passerelle Vertex{0} -> {1}",
    "de": "Vertex-Gateway{0} -> {1}"
  },
  "Vertex 网关已在后台运行 (PID={0}, {1})": {
    "en": "Vertex gateway is already running in background (PID={0}, {1})",
    "ja": "Vertex ゲートウェイは既にバックグラウンドで稼働中です (PID={0}, {1})",
    "ko": "Vertex 게이트웨이가 이미 백그라운드에서 실행 중입니다 (PID={0}, {1})",
    "es": "La pasarela Vertex ya se ejecuta en segundo plano (PID={0}, {1})",
    "fr": "La passerelle Vertex tourne déjà en arrière-plan (PID={0}, {1})",
    "de": "Vertex-Gateway läuft bereits im Hintergrund (PID={0}, {1})"
  },
  "Vertex 网关已在运行 -> {0}": {
    "en": "Vertex gateway already running -> {0}",
    "ja": "Vertex ゲートウェイ稼働中 -> {0}",
    "ko": "Vertex 게이트웨이 이미 실행 중 -> {0}",
    "es": "Pasarela Vertex ya activa -> {0}",
    "fr": "Passerelle Vertex déjà active -> {0}",
    "de": "Vertex-Gateway läuft bereits -> {0}"
  },
  "WebChannel 上行发送失败 (HTTP {0}): {1}": {
    "en": "WebChannel upstream send failed (HTTP {0}): {1}"
  },
  "WebChannel 上行发送异常: {0}": {
    "en": "WebChannel upstream send error: {0}"
  },
  "WebChannel 上行消息发送失败 (HTTP {0}): {1}": {
    "en": "WebChannel upstream message failed (HTTP {0}): {1}"
  },
  "WebChannel 会话已建立并关闭 (SID={0})": {
    "en": "WebChannel session established and closed cleanly (SID={0})"
  },
  "WebChannel 握手失败: {0}": {
    "en": "WebChannel handshake failed: {0}"
  },
  "WebChannel 握手网络异常: {0}": {
    "en": "WebChannel handshake network error: {0}"
  },
  "WebChannel 签名 Cookie: {0}": {
    "en": "WebChannel signing cookies: {0}"
  },
  "WebChannel 签名字段: {0}": {
    "en": "WebChannel signing key: {0}"
  },
  "WebChannel 请求超过 {0}s 超时且未收到事件载荷。": {
    "en": "WebChannel request timed out after {0}s without event payload."
  },
  "Working… ({0}s · Ctrl+C 中断)": {
    "en": "Working… ({0}s · Ctrl+C interrupt)",
    "ja": "Working… ({0}s · Ctrl+C 中断)",
    "ko": "Working… ({0}s · Ctrl+C 중단)",
    "es": "Working… ({0}s · Ctrl+C interrumpir)",
    "fr": "Working… ({0}s · Ctrl+C interrompre)",
    "de": "Working… ({0}s · Ctrl+C abbrechen)"
  },
  "[Agent 状态] {0}": {
    "en": "[Agent Status] {0}",
    "ja": "[Agent 状態] {0}",
    "ko": "[Agent 상태] {0}",
    "es": "[Estado Agent] {0}",
    "fr": "[État Agent] {0}",
    "de": "[Agent-Status] {0}"
  },
  "[当前剪贴板未命中] {0}": {
    "en": "[Clipboard unmatched] {0}"
  },
  "[当前剪贴板未命中] 仅提取到 {0} 个非登录键 ({1})，缺少 Google 登录核心 Cookie。": {
    "en": "[Clipboard unmatched] Found only {0} non-login keys ({1}); missing core Google auth cookies."
  },
  "[思考] {0}": {
    "en": "[Thinking] {0}",
    "ja": "[思考] {0}",
    "ko": "[사고] {0}",
    "es": "[Pensamiento] {0}",
    "fr": "[Réflexion] {0}",
    "de": "[Gedanken] {0}"
  },
  "[提示] 未能加载全屏 TUI ({0})，自动回退经典交互模式。": {
    "en": "[Notice] Failed to load full-screen TUI ({0}); falling back to classic REPL.",
    "ja": "[案内] フルスクリーン TUI を読み込めなかったため ({0})、従来 REPL に切り替えます。",
    "ko": "[안내] 풀스크린 TUI 로드 실패({0}); 클래식 REPL 모드로 전환합니다.",
    "es": "[Aviso] No se pudo cargar la TUI ({0}); usando REPL clásico.",
    "fr": "[Info] Impossible de charger le TUI ({0}) ; repli sur le REPL classique.",
    "de": "[Hinweis] Vollbild-TUI konnte nicht geladen werden ({0}); Fallback auf klassisches REPL."
  },
  "[检测到剪贴板更新] 提取到 {0} 个 Cookie 键 ({1})，但缺少 Google 登录核心字段 (__Secure-1PSID / SAPISID 等)，请确认选的是发往 gemini.google.com 的已登录请求。": {
    "en": "[Clipboard updated] Parsed {0} cookie keys ({1}), but core Google login cookies (`__Secure-1PSID` / `SAPISID`) are missing. Make sure you copied an authenticated request to `gemini.google.com`.",
    "ja": "[クリップボード更新] {0} 個の Cookie ({1}) を検出しましたが、Google ログイン必須キー (`__Secure-1PSID` / `SAPISID`) がありません。`gemini.google.com` 宛のログイン済みリクエストをコピーしてください。",
    "ko": "[클립보드 업데이트] {0}개 Cookie 키({1})를 추출했으나 Google 핵심 로그인 필드(`__Secure-1PSID` / `SAPISID`)가 없습니다. `gemini.google.com`으로 보낸 로그인된 요청인지 확인하세요.",
    "es": "[Portapapeles actualizado] Se extrajeron {0} claves ({1}), pero faltan cookies de sesión de Google (`__Secure-1PSID` / `SAPISID`).",
    "fr": "[Presse-papiers mis à jour] {0} clés extraites ({1}), mais les cookies Google (`__Secure-1PSID` / `SAPISID`) manquent.",
    "de": "[Zwischenablage aktualisiert] {0} Cookie-Schlüssel ({1}) gefunden, aber Google-Login-Cookies (`__Secure-1PSID` / `SAPISID`) fehlen."
  },
  "[检测到剪贴板更新，长度 {0}] {1}": {
    "en": "[Clipboard updated, length {0}] {1}"
  },
  "[请求:{0} 活跃:{1} 错误:{2}] (Ctrl+G 收起)": {
    "en": "[req:{0} active:{1} err:{2}] (Ctrl+G collapse)",
    "ja": "[要求:{0} 実行中:{1} エラー:{2}] (Ctrl+G 閉じる)",
    "ko": "[요청:{0} 활성:{1} 오류:{2}] (Ctrl+G 접기)",
    "es": "[pet:{0} act:{1} err:{2}] (Ctrl+G ocultar)",
    "fr": "[req:{0} act:{1} err:{2}] (Ctrl+G replier)",
    "de": "[Anfr:{0} aktiv:{1} Fehl:{2}] (Ctrl+G einklappen)"
  },
  "[附带本地文件: {0}]": {
    "en": "[Attached local file: {0}]",
    "ja": "[添付ローカルファイル: {0}]",
    "ko": "[첨부된 로컬 파일: {0}]",
    "es": "[Archivo local adjunto: {0}]",
    "fr": "[Fichier local joint : {0}]",
    "de": "[Angehängte lokale Datei: {0}]"
  },
  "`\"{0}{1} — Subagent 省配额转发\"` -> `model=\"{2}\", effort=\"{3}\", relay_enabled=True`": {
    "en": "`\"{0}{1} — Quota-saving Subagent relay\"` -> `model=\"{2}\", effort=\"{3}\", relay_enabled=True`"
  },
  "`\"{0} — Subagent 省配额转发\"` -> `model=\"{1}\", effort=\"{2}\", relay_enabled=True`": {
    "en": "`\"{0} — Quota-saving Subagent relay\"` -> `model=\"{1}\", effort=\"{2}\", relay_enabled=True`"
  },
  "`action_choice` 必须是卡片提供的按钮之一: {0}": {
    "en": "`action_choice` must match one of the card buttons: {0}"
  },
  "`agy plugin install` 失败: {0}": {
    "en": "`agy plugin install` failed: {0}"
  },
  "`auth.browser` 仅支持: {0}": {
    "en": "`auth.browser` only supports: {0}"
  },
  "`elicitation_index` 超出范围（可选 1-{0}）。": {
    "en": "`elicitation_index` out of range (valid: 1-{0})."
  },
  "`feature_mode` 仅支持: auto, {0}。": {
    "en": "`feature_mode` only supports: auto, {0}."
  },
  "`{0}` 当前未设置自定义覆盖。": {
    "en": "`{0}` currently has no custom override set.",
    "ja": "`{0}` には現在カスタム上書き設定がありません。",
    "ko": "`{0}`에 현재 사용자 지정 재정의가 설정되어 있지 않습니다.",
    "es": "`{0}` no tiene ningún valor personalizado configurado.",
    "fr": "`{0}` n'a pas de surcharge personnalisée active.",
    "de": "Für `{0}` ist derzeit kein benutzerdefinierter Wert gesetzt."
  },
  "`✦ 已切换至 {0}（轻量 flash_lite Subagent 转发已开启，远端会话上下文自动保持）。`": {
    "en": "`✦ Switched to {0} (lightweight flash_lite Subagent relay enabled; remote session context preserved).`"
  },
  "agx 模型选择器网关接入指南 ({0}: {1})": {
    "en": "agx Model Picker Gateway Integration Guide ({0}: {1})",
    "ja": "agx モデルセレクタ・ゲートウェイ接続ガイド ({0}: {1})",
    "ko": "agx 모델 선택기 게이트웨이 연결 가이드 ({0}: {1})",
    "es": "Guía de conexión de pasarela para selector de modelos agx ({0}: {1})",
    "fr": "Guide d'intégration passerelle sélecteur de modèles agx ({0} : {1})",
    "de": "agx-Modellauswahl-Gateway-Verbindungsleitfaden ({0}: {1})"
  },
  "agx 用户配置中心 ({0} · 已存在)": {
    "en": "agx User Configuration Center ({0} · exists)",
    "ja": "agx ユーザー設定センター ({0} · 作成済み)",
    "ko": "agx 사용자 설정 센터 ({0} · 존재함)",
    "es": "Centro de configuración de agx ({0} · existente)",
    "fr": "Centre de configuration utilisateur agx ({0} · existant)",
    "de": "agx-Benutzerkonfiguration ({0} · vorhanden)"
  },
  "agx 用户配置中心 ({0} · 使用自适应默认)": {
    "en": "agx User Configuration Center ({0} · using adaptive defaults)",
    "ja": "agx ユーザー設定センター ({0} · 自動適応デフォルト使用中)",
    "ko": "agx 사용자 설정 센터 ({0} · 적응형 기본값 사용 중)",
    "es": "Centro de configuración de agx ({0} · valores adaptativos por defecto)",
    "fr": "Centre de configuration utilisateur agx ({0} · valeurs adaptatives par défaut)",
    "de": "agx-Benutzerkonfiguration ({0} · adaptive Standardwerte)"
  },
  "agx 用户配置中心 ({0}{1})": {
    "en": "agx User Configuration Center ({0}{1})",
    "ja": "agx ユーザー設定センター ({0}{1})",
    "ko": "agx 사용자 설정 센터 ({0}{1})",
    "es": "Centro de configuración de agx ({0}{1})",
    "fr": "Centre de configuration utilisateur agx ({0}{1})",
    "de": "agx-Benutzerkonfiguration ({0}{1})"
  },
  "curl 执行失败: {0}": {
    "en": "curl execution failed: {0}"
  },
  "curl 诊断: {0}": {
    "en": "curl diagnostics: {0}"
  },
  "thinking 模式 -> {0}": {
    "en": "thinking mode -> {0}",
    "ja": "thinking モード -> {0}",
    "ko": "thinking 모드 -> {0}",
    "es": "modo thinking -> {0}",
    "fr": "mode thinking -> {0}",
    "de": "Thinking-Modus -> {0}"
  },
  "thinking 模式 -> {0} ({1})": {
    "en": "thinking mode -> {0} ({1})",
    "ja": "thinking モード -> {0} ({1})",
    "ko": "thinking 모드 -> {0} ({1})",
    "es": "modo thinking -> {0} ({1})",
    "fr": "mode thinking -> {0} ({1})",
    "de": "Thinking-Modus -> {0} ({1})"
  },
  "thinking 模式: {0} {1}": {
    "en": "thinking mode: {0} {1}",
    "ja": "thinking モード: {0} {1}",
    "ko": "thinking 모드: {0} {1}",
    "es": "modo thinking: {0} {1}",
    "fr": "mode thinking : {0} {1}",
    "de": "Thinking-Modus: {0} {1}"
  },
  "{0}                   开启全新会话（保留当前模型与参数）": {
    "en": "{0}                   Start a new session (keep current model & settings)",
    "ja": "{0}                   新規セッションを開始（現在のモデルと設定を維持）",
    "ko": "{0}                   새 세션 시작 (현재 모델 및 설정 유지)",
    "es": "{0}                   Iniciar nueva sesión (conservando modelo y parámetros)",
    "fr": "{0}                   Démarrer une nouvelle session (modèle et paramètres conservés)",
    "de": "{0}                   Neue Sitzung starten (Modell & Parameter behalten)"
  },
  "{0}                  复制最近一次助手回复到系统剪贴板": {
    "en": "{0}                  Copy latest assistant reply to system clipboard",
    "ja": "{0}                  直近のアシスタント回答をクリップボードにコピー",
    "ko": "{0}                  최근 어시스턴트 응답을 시스템 클립보드에 복사",
    "es": "{0}                  Copiar última respuesta del asistente al portapapeles",
    "fr": "{0}                  Copier la dernière réponse dans le presse-papiers",
    "de": "{0}                  Letzte Assistentenantwort in die Zwischenablage kopieren"
  },
  "{0}                  将当前模型/effort/通道保存为全局默认": {
    "en": "{0}                  Save current model/effort/transport as global defaults",
    "ja": "{0}                  現在のモデル・effort・チャネルをグローバル既定として保存",
    "ko": "{0}                  현재 모델/effort/채널을 전역 기본값으로 저장",
    "es": "{0}                  Guardar modelo/effort/canal como predeterminados globales",
    "fr": "{0}                  Enregistrer modèle/effort/canal par défaut",
    "de": "{0}                  Aktuelles Modell/Effort/Kanal als Standard speichern"
  },
  "{0}           交互选择最近一轮的选择题、确认卡或推荐追问": {
    "en": "{0}           Answer latest questionnaire, confirmation card, or follow-ups",
    "ja": "{0}           直近ターンのアンケート・確認カード・推奨質問を対話選択",
    "ko": "{0}           최근 턴의 설문, 확인 카드 또는 추천 후속 질문 선택",
    "es": "{0}           Responder cuestionario, confirmación o sugerencias recientes",
    "fr": "{0}           Répondre au questionnaire, à la carte ou aux suggestions",
    "de": "{0}           Letzten Fragebogen, Bestätigungskarte oder Optionen wählen"
  },
  "{0}           切换通道（http / webchannel）": {
    "en": "{0}           Switch transport channel (http / webchannel)",
    "ja": "{0}           通信チャネルを切り替え（http / webchannel）",
    "ko": "{0}           전송 채널 전환 (http / webchannel)",
    "es": "{0}           Cambiar canal de transporte (http / webchannel)",
    "fr": "{0}           Changer de canal (http / webchannel)",
    "de": "{0}           Transportkanal wechseln (http / webchannel)"
  },
  "{0}          切换思考过程显示（expanded / compact / off）": {
    "en": "{0}          Switch thinking display (expanded / compact / off)",
    "ja": "{0}          思考プロセス表示を切り替え（expanded / compact / off）",
    "ko": "{0}          사고 과정 표시 전환 (expanded / compact / off)",
    "es": "{0}          Cambiar visualización de pensamiento (expanded / compact / off)",
    "fr": "{0}          Changer l'affichage de réflexion (expanded / compact / off)",
    "de": "{0}          Gedankenanzeige wechseln (expanded / compact / off)"
  },
  "{0}       退出交互模式（以 // 开头可发送字面 / 文本）": {
    "en": "{0}       Exit interactive mode (prefix `//` to send literal `/`)",
    "ja": "{0}       対話モードを終了（先頭 `//` で通常の `/` テキスト送信）",
    "ko": "{0}       대화형 모드 종료 (`//`로 시작해 일반 `/` 전송)",
    "es": "{0}       Salir del modo interactivo (usa `//` para enviar `/` literal)",
    "fr": "{0}       Quitter le mode interactif (`//` pour envoyer un `/` littéral)",
    "de": "{0}       Interaktiven Modus beenden (`//` für literales `/`)"
  },
  "{0}      切换 Agent 子模式（auto / remy / janus / vesper / chat）": {
    "en": "{0}      Switch Agent sub-mode (auto / remy / janus / vesper / chat)",
    "ja": "{0}      Agent サブモードを切り替え（auto / remy / janus / vesper / chat）",
    "ko": "{0}      Agent 하위 모드 전환 (auto / remy / janus / vesper / chat)",
    "es": "{0}      Cambiar submodo de Agent (auto / remy / janus / vesper / chat)",
    "fr": "{0}      Changer le sous-mode Agent (auto / remy / janus / vesper / chat)",
    "de": "{0}      Agent-Untermodus wechseln (auto / remy / janus / vesper / chat)"
  },
  "{0}      查看或热切模型（如 /m carbon、/m neon、/m hydrogen）": {
    "en": "{0}      View or hot-switch model (e.g. /m carbon, /m neon, /m hydrogen)",
    "ja": "{0}      モデルを表示・即時切替（例: /m carbon, /m neon, /m hydrogen）",
    "ko": "{0}      모델 확인 또는 즉시 전환 (예: /m carbon, /m neon, /m hydrogen)",
    "es": "{0}      Ver o cambiar modelo en caliente (ej. /m carbon, /m neon, /m hydrogen)",
    "fr": "{0}      Voir ou changer de modèle à chaud (ex. /m carbon, /m neon, /m hydrogen)",
    "de": "{0}      Modell anzeigen oder wechseln (z. B. /m carbon, /m neon, /m hydrogen)"
  },
  "{0}     切换思考强度（auto / low / medium / high / max）": {
    "en": "{0}     Switch thinking effort (auto / low / medium / high / max)",
    "ja": "{0}     思考強度を切り替え（auto / low / medium / high / max）",
    "ko": "{0}     사고 강도 전환 (auto / low / medium / high / max)",
    "es": "{0}     Cambiar intensidad de pensamiento (auto / low / medium / high / max)",
    "fr": "{0}     Changer l'intensité de réflexion (auto / low / medium / high / max)",
    "de": "{0}     Denkintensität wechseln (auto / low / medium / high / max)"
  },
  "{0}     恢复最近会话，或接续指定 ID / 网页URL / 分享链接": {
    "en": "{0}     Resume latest session, or continue ID / web URL / share link",
    "ja": "{0}     直近セッションを再開、または ID / Web URL / 共有リンクを継続",
    "ko": "{0}     최근 세션 복원 또는 지정 ID / 웹 URL / 공유 링크 이어하기",
    "es": "{0}     Retomar última sesión o continuar ID / URL web / enlace",
    "fr": "{0}     Reprendre la dernière session ou un ID / URL web / lien",
    "de": "{0}     Letzte Sitzung oder ID / Web-URL / Share-Link fortsetzen"
  },
  "{0}     查看/生成 Vertex AI 网关配置、API Key 与调用代码": {
    "en": "{0}     View/generate Vertex AI gateway config, API key & snippets",
    "ja": "{0}     Vertex AI ゲートウェイ設定・API キー・コード例の表示・生成",
    "ko": "{0}     Vertex AI 게이트웨이 설정, API Key 및 예제 조회/생성",
    "es": "{0}     Ver/generar pasarela Vertex AI, clave API y ejemplos",
    "fr": "{0}     Voir/générer la passerelle Vertex AI, clé API et exemples",
    "de": "{0}     Vertex-AI-Gateway, API-Key & Codebeispiele anzeigen/erzeugen"
  },
  "{0}   通道: {1}   排版: {2}": {
    "en": "{0}   transport: {1}   format: {2}",
    "ja": "{0}   チャネル: {1}   整形: {2}",
    "ko": "{0}   채널: {1}   포맷: {2}",
    "es": "{0}   canal: {1}   formato: {2}",
    "fr": "{0}   canal : {1}   format : {2}",
    "de": "{0}   Kanal: {1}   Format: {2}"
  },
  "{0}  切换去 Markdown 策略（auto / plain / raw）": {
    "en": "{0}  Switch Markdown cleanup policy (auto / plain / raw)",
    "ja": "{0}  Markdown 整形ポリシーを切り替え（auto / plain / raw）",
    "ko": "{0}  Markdown 정제 정책 전환 (auto / plain / raw)",
    "es": "{0}  Cambiar política Markdown (auto / plain / raw)",
    "fr": "{0}  Changer le nettoyage Markdown (auto / plain / raw)",
    "de": "{0}  Markdown-Strategie wechseln (auto / plain / raw)"
  },
  "{0}  查看可用模型 / 当前状态 / 远端会话列表": {
    "en": "{0}  View available models / current status / remote sessions",
    "ja": "{0}  利用可能モデル / 現在の状態 / リモートセッション一覧を表示",
    "ko": "{0}  사용 가능 모델 / 현재 상태 / 원격 세션 목록 보기",
    "es": "{0}  Ver modelos disponibles / estado / sesiones remotas",
    "fr": "{0}  Voir modèles disponibles / état / sessions distantes",
    "de": "{0}  Verfügbare Modelle / Status / Remote-Sitzungen anzeigen"
  },
  "{0}  查看本轮历史 / 刷新登录同步 / 清屏": {
    "en": "{0}  View turn history / refresh login sync / clear screen",
    "ja": "{0}  履歴表示 / ログイン再同期 / 画面クリア",
    "ko": "{0}  대화 기록 보기 / 로그인 동기화 갱신 / 화면 지우기",
    "es": "{0}  Ver historial / resincronizar sesión / limpiar pantalla",
    "fr": "{0}  Historique / resynchroniser connexion / effacer l'écran",
    "de": "{0}  Verlauf / Login-Sync / Bildschirm leeren"
  },
  "{0} ({1}s · Esc/Ctrl+C 中断)": {
    "en": "{0} ({1}s · Esc/Ctrl+C interrupt)",
    "ja": "{0} ({1}s · Esc/Ctrl+C 中断)",
    "ko": "{0} ({1}s · Esc/Ctrl+C 중단)",
    "es": "{0} ({1}s · Esc/Ctrl+C interrumpir)",
    "fr": "{0} ({1}s · Échap/Ctrl+C interrompre)",
    "de": "{0} ({1}s · Esc/Ctrl+C abbrechen)"
  },
  "{0} (最终修订)": {
    "en": "{0} (final revision)",
    "ja": "{0} (最終改訂)",
    "ko": "{0} (최종 수정본)",
    "es": "{0} (revisión final)",
    "fr": "{0} (révision finale)",
    "de": "{0} (Endfassung)"
  },
  "{0} Agent 子模式切换为: {1}": {
    "en": "{0} Agent sub-mode switched to: {1}",
    "ja": "{0} Agent サブモードを切り替えました: {1}",
    "ko": "{0} Agent 하위 모드 전환됨: {1}",
    "es": "{0} Submodo de Agent cambiado a: {1}",
    "fr": "{0} Sous-mode Agent basculé sur : {1}",
    "de": "{0} Agent-Untermodus gewechselt zu: {1}"
  },
  "{0} Markdown 排版模式: {1}": {
    "en": "{0} Markdown formatting mode: {1}",
    "ja": "{0} Markdown 整形モード: {1}",
    "ko": "{0} Markdown 포맷 모드: {1}",
    "es": "{0} Modo de formato Markdown: {1}",
    "fr": "{0} Mode de formatage Markdown : {1}",
    "de": "{0} Markdown-Formatierungsmodus: {1}"
  },
  "{0} thinking 模式: {1} {2}": {
    "en": "{0} thinking mode: {1} {2}",
    "ja": "{0} thinking モード: {1} {2}",
    "ko": "{0} thinking 모드: {1} {2}",
    "es": "{0} modo thinking: {1} {2}",
    "fr": "{0} mode thinking : {1} {2}",
    "de": "{0} Thinking-Modus: {1} {2}"
  },
  "{0} {1} · Esc 中断": {
    "en": "{0} {1} · Esc interrupt",
    "ja": "{0} {1} · Esc 中断",
    "ko": "{0} {1} · Esc 중단",
    "es": "{0} {1} · Esc interrumpir",
    "fr": "{0} {1} · Échap interrompre",
    "de": "{0} {1} · Esc abbrechen"
  },
  "{0} {1} · 按 Esc 或 Ctrl+C 中断": {
    "en": "{0} {1} · press Esc or Ctrl+C to interrupt",
    "ja": "{0} {1} · Esc または Ctrl+C で中断",
    "ko": "{0} {1} · Esc 또는 Ctrl+C로 중단",
    "es": "{0} {1} · pulsa Esc o Ctrl+C para interrumpir",
    "fr": "{0} {1} · Échap ou Ctrl+C pour interrompre",
    "de": "{0} {1} · Esc oder Ctrl+C zum Abbrechen"
  },
  "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab 换effort · Ctrl+O 切换思考 · / 命令]": {
    "en": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab effort · Ctrl+O thoughts · / cmds]",
    "ja": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab 強度 · Ctrl+O 思考 · / コマンド]",
    "ko": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab 강도 · Ctrl+O 사고 · / 명령]",
    "es": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab nivel · Ctrl+O pensar · / cmds]",
    "fr": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab effort · Ctrl+O pensée · / cmds]",
    "de": "{0} | effort:{1} | think:{2} | {3} | {4}   [Shift+Tab Stufe · Ctrl+O Gedanken · / Befehle]"
  },
  "{0} · Esc 中断": {
    "en": "{0} · Esc interrupt",
    "ja": "{0} · Esc 中断",
    "ko": "{0} · Esc 중단",
    "es": "{0} · Esc interrumpir",
    "fr": "{0} · Échap interrompre",
    "de": "{0} · Esc abbrechen"
  },
  "{0} · 按 Esc 或 Ctrl+C 中断": {
    "en": "{0} · press Esc or Ctrl+C to interrupt",
    "ja": "{0} · Esc または Ctrl+C で中断",
    "ko": "{0} · Esc 또는 Ctrl+C로 중단",
    "es": "{0} · pulsa Esc o Ctrl+C para interrumpir",
    "fr": "{0} · Échap ou Ctrl+C pour interrompre",
    "de": "{0} · Esc oder Ctrl+C zum Abbrechen"
  },
  "{0} 一键切换为 {1} (flash_lite Subagent 转发)": {
    "en": "{0} 1-click switch to {1} (flash_lite Subagent relay)",
    "ja": "{0} ワンクリックで {1} に切替 (flash_lite Subagent 転送)",
    "ko": "{0} {1}(으)로 원클릭 전환 (flash_lite Subagent 전달)",
    "es": "{0} Cambio en 1 clic a {1} (reenvío Subagent flash_lite)",
    "fr": "{0} Bascule en 1 clic vers {1} (relais Subagent flash_lite)",
    "de": "{0} 1-Klick-Wechsel zu {1} (flash_lite-Subagent-Relay)"
  },
  "{0} 中不存在 agx 配置，跳过。": {
    "en": "No agx configuration found in {0}; skipped.",
    "ja": "{0} に agx 設定が存在しないためスキップしました。",
    "ko": "{0}에 agx 설정이 없어 건너뜁니다.",
    "es": "No existe configuración de agx en {0}; omitido.",
    "fr": "Aucune configuration agx dans {0} ; ignoré.",
    "de": "Keine agx-Konfiguration in {0} vorhanden; übersprungen."
  },
  "{0} 中已存在手工编写的 [model_providers.agx] 或 [profiles.agx]，为避免覆盖未自动改写。": {
    "en": "{0} already contains a manual `[model_providers.agx]` or `[profiles.agx]` section; skipped to avoid overwriting.",
    "ja": "{0} には手動作成された `[model_providers.agx]` または `[profiles.agx]` が既に存在するため上書きを回避しました。",
    "ko": "{0}에 수동 작성된 `[model_providers.agx]` 또는 `[profiles.agx]`가 이미 있어 덮어쓰지 않았습니다.",
    "es": "{0} ya contiene `[model_providers.agx]` o `[profiles.agx]` manual; no se modificó.",
    "fr": "{0} contient déjà `[model_providers.agx]` ou `[profiles.agx]` ; écriture annulée.",
    "de": "{0} enthält bereits manuelles `[model_providers.agx]` oder `[profiles.agx]`; nicht überschrieben."
  },
  "{0} 会话状态: {1}   通道: {2}   排版: {3}": {
    "en": "{0} Session: {1}   transport: {2}   format: {3}",
    "ja": "{0} セッション: {1}   チャネル: {2}   整形: {3}",
    "ko": "{0} 세션 상태: {1}   채널: {2}   포맷: {3}",
    "es": "{0} Sesión: {1}   canal: {2}   formato: {3}",
    "fr": "{0} Session : {1}   canal : {2}   format : {3}",
    "de": "{0} Sitzung: {1}   Kanal: {2}   Format: {3}"
  },
  "{0} 传输通道切换为: {1}": {
    "en": "{0} Transport channel switched to: {1}",
    "ja": "{0} 通信チャネルを切り替えました: {1}",
    "ko": "{0} 전송 채널 전환됨: {1}",
    "es": "{0} Canal de transporte cambiado a: {1}",
    "fr": "{0} Canal de transport basculé sur : {1}",
    "de": "{0} Transportkanal gewechselt zu: {1}"
  },
  "{0} 已切换 effort 为 {1} {2}": {
    "en": "{0} Switched effort to {1} {2}",
    "ja": "{0} effort を {1} に切り替えました {2}",
    "ko": "{0} effort를 {1}(으)로 전환했습니다 {2}",
    "es": "{0} Effort cambiado a {1} {2}",
    "fr": "{0} Effort changé en {1} {2}",
    "de": "{0} Effort gewechselt zu {1} {2}"
  },
  "{0} 已切换模型为 {1} {2}": {
    "en": "{0} Switched model to {1} {2}",
    "ja": "{0} モデルを {1} に切り替えました {2}",
    "ko": "{0} 모델을 {1}(으)로 전환했습니다 {2}",
    "es": "{0} Modelo cambiado a {1} {2}",
    "fr": "{0} Modèle changé en {1} {2}",
    "de": "{0} Modell gewechselt zu {1} {2}"
  },
  "{0} 已复制代码块 #{1} ({2}, {3} 字符)": {
    "en": "{0} Copied code block #{1} ({2}, {3} chars)",
    "ja": "{0} コードブロック #{1} をコピーしました ({2}, {3} 文字)",
    "ko": "{0} 코드 블록 #{1} 복사됨 ({2}, {3}자)",
    "es": "{0} Bloque de código #{1} copiado ({2}, {3} caracteres)",
    "fr": "{0} Bloc de code #{1} copié ({2}, {3} caractères)",
    "de": "{0} Codeblock #{1} kopiert ({2}, {3} Zeichen)"
  },
  "{0} 已复制最近一次助手回复到剪贴板 ({1} 字符){2}": {
    "en": "{0} Copied latest assistant reply to clipboard ({1} chars){2}",
    "ja": "{0} 直近のアシスタント回答をクリップボードにコピーしました ({1} 文字){2}",
    "ko": "{0} 최근 어시스턴트 응답을 클립보드에 복사했습니다 ({1}자){2}",
    "es": "{0} Última respuesta copiada al portapapeles ({1} caracteres){2}",
    "fr": "{0} Dernière réponse copiée dans le presse-papiers ({1} caractères){2}",
    "de": "{0} Letzte Antwort in die Zwischenablage kopiert ({1} Zeichen){2}"
  },
  "{0} 已导出 {1} 轮对话到: {2}": {
    "en": "{0} Exported {1} conversation turns to: {2}",
    "ja": "{0} {1} ターンの会話をエクスポートしました: {2}",
    "ko": "{0} {1}턴의 대화를 내보냈습니다: {2}",
    "es": "{0} Exportados {1} turnos de conversación a: {2}",
    "fr": "{0} {1} tours de conversation exportés vers : {2}",
    "de": "{0} {1} Gesprächsrunden exportiert nach: {2}"
  },
  "{0} 已持久化为全局默认: 模型={1} | effort={2} | mode={3}": {
    "en": "{0} Saved as global defaults: model={1} | effort={2} | mode={3}",
    "ja": "{0} グローバル既定として保存しました: モデル={1} | effort={2} | mode={3}",
    "ko": "{0} 전역 기본값으로 저장됨: 모델={1} | effort={2} | mode={3}",
    "es": "{0} Guardado como predeterminado global: modelo={1} | effort={2} | mode={3}",
    "fr": "{0} Enregistré par défaut : modèle={1} | effort={2} | mode={3}",
    "de": "{0} Als globaler Standard gespeichert: Modell={1} | effort={2} | mode={3}"
  },
  "{0} 已接续会话: {1}{2} ({3} 轮历史)": {
    "en": "{0} Resumed conversation: {1}{2} ({3} turns)",
    "ja": "{0} セッションを再開しました: {1}{2} ({3} ターン履歴)",
    "ko": "{0} 세션 이어하기 완료: {1}{2} ({3}턴 기록)",
    "es": "{0} Conversación retomada: {1}{2} ({3} turnos)",
    "fr": "{0} Session reprise : {1}{2} ({3} tours)",
    "de": "{0} Sitzung fortgesetzt: {1}{2} ({3} Runden)"
  },
  "{0} 已接续最近会话: {1}": {
    "en": "{0} Resumed latest session: {1}",
    "ja": "{0} 直近セッションを再開しました: {1}",
    "ko": "{0} 최근 세션 이어하기: {1}",
    "es": "{0} Última sesión retomada: {1}",
    "fr": "{0} Dernière session reprise : {1}",
    "de": "{0} Letzte Sitzung fortgesetzt: {1}"
  },
  "{0} 当前模型: {1}   effort: {2}   thinking: {3}": {
    "en": "{0} Model: {1}   effort: {2}   thinking: {3}",
    "ja": "{0} モデル: {1}   effort: {2}   thinking: {3}",
    "ko": "{0} 현재 모델: {1}   effort: {2}   thinking: {3}",
    "es": "{0} Modelo: {1}   effort: {2}   thinking: {3}",
    "fr": "{0} Modèle : {1}   effort : {2}   thinking : {3}",
    "de": "{0} Modell: {1}   effort: {2}   thinking: {3}"
  },
  "{0} 思考中 ({1}s)... Esc/Ctrl+C 中断": {
    "en": "{0} Thinking ({1}s)... Esc/Ctrl+C interrupt",
    "ja": "{0} 思考中 ({1}s)... Esc/Ctrl+C で中断",
    "ko": "{0} 사고 중 ({1}s)... Esc/Ctrl+C 중단",
    "es": "{0} Pensando ({1}s)... Esc/Ctrl+C interrumpir",
    "fr": "{0} Réflexion ({1}s)... Échap/Ctrl+C interrompre",
    "de": "{0} Denkt nach ({1}s)... Esc/Ctrl+C abbrechen"
  },
  "{0} 思考中 ({1}s)... 按 Esc 或 Ctrl+C 中断 (活跃思考自动续期 · 空闲上限 {2}s)": {
    "en": "{0} Thinking ({1}s)... Esc/Ctrl+C to interrupt (auto-renews while active · idle limit {2}s)",
    "ja": "{0} 思考中 ({1}s)... Esc または Ctrl+C で中断 (アクティブ思考中は自動延長 · 無通信上限 {2}s)",
    "ko": "{0} 사고 중 ({1}s)... Esc 또는 Ctrl+C로 중단 (활성 사고 중 자동 연장 · 유휴 상한 {2}s)",
    "es": "{0} Pensando ({1}s)... Esc o Ctrl+C para interrumpir (autorrenovable · límite inactivo {2}s)",
    "fr": "{0} Réflexion ({1}s)... Échap ou Ctrl+C pour interrompre (renouvellement auto · inactivité max {2}s)",
    "de": "{0} Denkt nach ({1}s)... Esc oder Ctrl+C zum Abbrechen (Auto-Verlängerung · Idle-Limit {2}s)"
  },
  "{0} 模型={1} | effort={2} | mode={3} | feature={4}": {
    "en": "{0} model={1} | effort={2} | mode={3} | feature={4}",
    "ja": "{0} モデル={1} | effort={2} | mode={3} | feature={4}",
    "ko": "{0} 모델={1} | effort={2} | mode={3} | feature={4}",
    "es": "{0} modelo={1} | effort={2} | mode={3} | feature={4}",
    "fr": "{0} modèle={1} | effort={2} | mode={3} | feature={4}",
    "de": "{0} Modell={1} | effort={2} | mode={3} | feature={4}"
  },
  "{0} 模型={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}": {
    "en": "{0} model={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}",
    "ja": "{0} モデル={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}",
    "ko": "{0} 모델={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}",
    "es": "{0} modelo={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}",
    "fr": "{0} modèle={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}",
    "de": "{0} Modell={1} | input={2} | mode_id={3} | effort={4} | mode={5} | feature={6}"
  },
  "{0} 模型={1}{2} {3} effort={4} {5} 通道={6} {7} Agent={8}": {
    "en": "{0} model={1}{2} {3} effort={4} {5} transport={6} {7} Agent={8}",
    "ja": "{0} モデル={1}{2} {3} effort={4} {5} チャネル={6} {7} Agent={8}",
    "ko": "{0} 모델={1}{2} {3} effort={4} {5} 채널={6} {7} Agent={8}",
    "es": "{0} modelo={1}{2} {3} effort={4} {5} canal={6} {7} Agent={8}",
    "fr": "{0} modèle={1}{2} {3} effort={4} {5} canal={6} {7} Agent={8}",
    "de": "{0} Modell={1}{2} {3} effort={4} {5} Kanal={6} {7} Agent={8}"
  },
  "生效配置: 模型={0} | effort={1} | 通道={2} | Agent={3}": {
    "en": "Effective config: model={0} | effort={1} | transport={2} | Agent={3}",
    "ja": "有効な設定: モデル={0} | effort={1} | チャネル={2} | Agent={3}",
    "ko": "적용된 설정: 모델={0} | effort={1} | 채널={2} | Agent={3}",
    "es": "Config activa: modelo={0} | effort={1} | canal={2} | Agent={3}",
    "fr": "Config active : modèle={0} | effort={1} | canal={2} | Agent={3}",
    "de": "Aktive Konfig: Modell={0} | effort={1} | Kanal={2} | Agent={3}"
  },
  "{0} 顶层不是 JSON 对象，已中止写入。": {
    "en": "Top-level JSON in {0} is not an object; write aborted.",
    "ja": "{0} のトップレベルが JSON オブジェクトではないため書き込みを中止しました。",
    "ko": "{0}의 최상위 구조가 JSON 객체가 아니어서 쓰기를 중단했습니다.",
    "es": "El nivel superior de {0} no es un objeto JSON; escritura cancelada.",
    "fr": "La racine de {0} n'est pas un objet JSON ; écriture annulée.",
    "de": "Oberste Ebene in {0} ist kein JSON-Objekt; Schreibvorgang abgebrochen."
  },
  "{0} 顶层不是 JSON 对象，已中止写入以保护原文件。": {
    "en": "Top-level JSON in {0} is not an object; write aborted to protect original file.",
    "ja": "{0} のトップレベルが JSON オブジェクトではないため、元ファイル保護のため中止しました。",
    "ko": "{0}의 최상위가 JSON 객체가 아니므로 원본 파일 보호를 위해 쓰기를 중단했습니다.",
    "es": "El nivel superior de {0} no es un objeto JSON; cancelado para proteger el archivo.",
    "fr": "La racine de {0} n'est pas un objet JSON ; annulé pour protéger le fichier original.",
    "de": "{0} ist auf oberster Ebene kein JSON-Objekt; zum Schutz der Originaldatei abgebrochen."
  },
  "{0}加固型远程 HTTP MCP 配置 ({1}, 权限 0600)": {
    "en": "{0}hardened remote HTTP MCP config ({1}, mode 0600)",
    "ja": "{0}強化型リモート HTTP MCP 設定 ({1}, 権限 0600)",
    "ko": "{0}보안 강화 원격 HTTP MCP 설정 ({1}, 권한 0600)",
    "es": "{0}configuración remota blindada HTTP MCP ({1}, permisos 0600)",
    "fr": "{0}configuration distante durcie HTTP MCP ({1}, permissions 0600)",
    "de": "{0}gehärtete Remote-HTTP-MCP-Konfiguration ({1}, Modus 0600)"
  },
  "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab 换effort · Ctrl+O 切换思考 · / 命令]": {
    "en": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab effort · Ctrl+O thoughts · / cmds]",
    "ja": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab 強度 · Ctrl+O 思考 · / コマンド]",
    "ko": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab 강도 · Ctrl+O 사고 · / 명령]",
    "es": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab nivel · Ctrl+O pensar · / cmds]",
    "fr": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab effort · Ctrl+O pensée · / cmds]",
    "de": "| effort:{0} | think:{1} | {2} | {3}   [Shift+Tab Stufe · Ctrl+O Gedanken · / Befehle]"
  },
  "· 峰值 {0}": {
    "en": "· peak {0}",
    "ja": "· ピーク {0}",
    "ko": "· 피크 {0}",
    "es": "· pico {0}",
    "fr": "· pic {0}",
    "de": "· Spitze {0}"
  },
  " · 峰值 {0}": {
    "en": " · peak {0}",
    "ja": " · ピーク {0}",
    "ko": " · 피크 {0}",
    "es": " · pico {0}",
    "fr": " · pic {0}",
    "de": " · Spitze {0}"
  },
  "· 总 {0}s": {
    "en": "· total {0}s",
    "ja": "· 計 {0}s",
    "ko": "· 총 {0}s",
    "es": "· total {0}s",
    "fr": "· total {0}s",
    "de": "· gesamt {0}s"
  },
  "· 搜索: {0}": {
    "en": "· search: {0}",
    "ja": "· 検索: {0}",
    "ko": "· 검색: {0}",
    "es": "· buscar: {0}",
    "fr": "· recherche : {0}",
    "de": "· Suche: {0}"
  },
  " · 搜索: {0}": {
    "en": " · search: {0}",
    "ja": " · 検索: {0}",
    "ko": " · 검색: {0}",
    "es": " · buscar: {0}",
    "fr": " · recherche : {0}",
    "de": " · Suche: {0}"
  },
  "· 过滤: {0}": {
    "en": "· filter: {0}",
    "ja": "· フィルタ: {0}",
    "ko": "· 필터: {0}",
    "es": "· filtro: {0}",
    "fr": "· filtre : {0}",
    "de": "· Filter: {0}"
  },
  " · 过滤: {0}": {
    "en": " · filter: {0}",
    "ja": " · フィルタ: {0}",
    "ko": " · 필터: {0}",
    "es": " · filtro: {0}",
    "fr": " · filtre : {0}",
    "de": " · Filter: {0}"
  },
  "↑ 上方还有 {0} 条…": {
    "en": "↑ {0} more above…",
    "ja": "↑ 上にさらに {0} 件…",
    "ko": "↑ 위에 {0}개 더 있음…",
    "es": "↑ {0} más arriba…",
    "fr": "↑ {0} de plus au-dessus…",
    "de": "↑ {0} weitere oben…"
  },
  "↑ 历史回看 ({0}% · 行 {1}-{2}/{3}) · 触控板/↑↓ 滚动 · PgUp/PgDn 快翻 · End 回到底部": {
    "en": "↑ History view ({0}% · lines {1}-{2}/{3}) · Trackpad/↑↓ scroll · PgUp/PgDn page · End bottom",
    "ja": "↑ 履歴表示 ({0}% · 行 {1}-{2}/{3}) · トラックパッド/↑↓ スクロール · PgUp/PgDn · End で末尾へ",
    "ko": "↑ 기록 보기 ({0}% · 줄 {1}-{2}/{3}) · 트랙패드/↑↓ 스크롤 · PgUp/PgDn · End 맨 아래로",
    "es": "↑ Historial ({0}% · líneas {1}-{2}/{3}) · Trackpad/↑↓ desplazar · PgUp/PgDn · End ir al final",
    "fr": "↑ Historique ({0}% · lignes {1}-{2}/{3}) · Pavé tactile/↑↓ · PgUp/PgDn · Fin revenir en bas",
    "de": "↑ Verlauf ({0}% · Zeilen {1}-{2}/{3}) · Trackpad/↑↓ scrollen · PgUp/PgDn · End zum Ende"
  },
  "↓ 下方还有 {0} 条…": {
    "en": "↓ {0} more below…",
    "ja": "↓ 下にさらに {0} 件…",
    "ko": "↓ 아래에 {0}개 더 있음…",
    "es": "↓ {0} más abajo…",
    "fr": "↓ {0} de plus en dessous…",
    "de": "↓ {0} weitere unten…"
  },
  "◎ 会话状态: {0}   通道: {1}   排版: {2}": {
    "en": "◎ Session: {0}   transport: {1}   format: {2}",
    "ja": "◎ セッション: {0}   チャネル: {1}   整形: {2}",
    "ko": "◎ 세션 상태: {0}   채널: {1}   포맷: {2}",
    "es": "◎ Sesión: {0}   canal: {1}   formato: {2}",
    "fr": "◎ Session : {0}   canal : {1}   format : {2}",
    "de": "◎ Sitzung: {0}   Kanal: {1}   Format: {2}"
  },
  "✎ 输入问题 {0} 的自定义回答": {
    "en": "✎ Enter custom answer for Question {0}",
    "ja": "✎ 設問 {0} の自由回答を入力",
    "ko": "✎ 문항 {0}의 직접 답변 입력",
    "es": "✎ Escribe respuesta personalizada para la pregunta {0}",
    "fr": "✎ Saisissez une réponse libre pour la question {0}",
    "de": "✎ Eigene Antwort für Frage {0} eingeben"
  },
  "❖ 交互选择（{0} 个问题）": {
    "en": "❖ Interactive Questionnaire ({0} questions)",
    "ja": "❖ 対話選択アンケート（{0} 問）",
    "ko": "❖ 대화형 설문 ({0}개 문항)",
    "es": "❖ Selección interactiva ({0} preguntas)",
    "fr": "❖ Questionnaire interactif ({0} questions)",
    "de": "❖ Interaktive Auswahl ({0} Fragen)"
  },
  "一键切换为 {0} (flash_lite Subagent 转发)": {
    "en": "1-click switch to {0} (flash_lite Subagent relay)",
    "ja": "ワンクリックで {0} に切替 (flash_lite Subagent 転送)",
    "ko": "{0}(으)로 원클릭 전환 (flash_lite Subagent 전달)",
    "es": "Cambio en 1 clic a {0} (reenvío Subagent flash_lite)",
    "fr": "Bascule en 1 clic vers {0} (relais Subagent flash_lite)",
    "de": "1-Klick-Wechsel zu {0} (flash_lite-Subagent-Relay)"
  },
  "上次同步: {0} | 登录状态: {1}": {
    "en": "Last sync: {0} | Auth status: {1}",
    "ja": "最終同期: {0} | ログイン状態: {1}",
    "ko": "마지막 동기화: {0} | 로그인 상태: {1}",
    "es": "Última sinc.: {0} | Estado de sesión: {1}",
    "fr": "Dernière synchro : {0} | Connexion : {1}",
    "de": "Letzter Sync: {0} | Anmeldestatus: {1}"
  },
  "下行片段: {0}": {
    "en": "Downstream snippet: {0}"
  },
  "不支持的 Key 风格 '{0}'，可选: vertex / aiza": {
    "en": "Unsupported key style '{0}'; choose from: vertex / aiza",
    "ja": "未対応のキースタイル '{0}' です（選択可: vertex / aiza）",
    "ko": "지원하지 않는 키 스타일 '{0}' (선택 가능: vertex / aiza)",
    "es": "Estilo de clave no compatible '{0}'; opciones: vertex / aiza",
    "fr": "Style de clé non pris en charge '{0}' ; choix : vertex / aiza",
    "de": "Nicht unterstützter Key-Stil '{0}'; wählbar: vertex / aiza"
  },
  "不支持的浏览器标识: {0}（可选: {1}）": {
    "en": "Unsupported browser identifier: {0} (available: {1})",
    "ja": "未対応のブラウザ指定: {0}（選択可: {1}）",
    "ko": "지원하지 않는 브라우저 식별자: {0} (선택 가능: {1})",
    "es": "Navegador no compatible: {0} (disponibles: {1})",
    "fr": "Navigateur non pris en charge : {0} (choix : {1})",
    "de": "Nicht unterstützter Browser: {0} (wählbar: {1})"
  },
  "不支持的目标客户端 '{0}'，可选: {1}": {
    "en": "Unsupported target client '{0}'; available: {1}",
    "ja": "未対応の対象クライアント '{0}'（選択可: {1}）",
    "ko": "지원하지 않는 대상 클라이언트 '{0}' (선택 가능: {1})",
    "es": "Cliente destino no compatible '{0}'; disponibles: {1}",
    "fr": "Client cible non pris en charge '{0}' ; disponibles : {1}",
    "de": "Nicht unterstützter Ziel-Client '{0}'; verfügbar: {1}"
  },
  "不支持的语言代码 `{0}`。可选内置语言: {1}": {
    "en": "Unsupported language code `{0}`. Built-in languages: {1}",
    "ja": "未対応の言語コード `{0}` です。内蔵対応言語: {1}",
    "ko": "지원하지 않는 언어 코드 `{0}`입니다. 내장 지원 언어: {1}",
    "es": "Código de idioma no compatible `{0}`. Idiomas integrados: {1}",
    "fr": "Code langue non pris en charge `{0}`. Langues intégrées : {1}",
    "de": "Nicht unterstützter Sprachcode `{0}`. Integrierte Sprachen: {1}"
  },
  "不支持的语言代码 `{0}`。可选内置语言: {1}（或在 ~/.config/agx/locales/<code>.json 放置自定义语言包）": {
    "en": "Unsupported language code `{0}`. Built-in languages: {1} (or place a custom pack at `~/.config/agx/locales/<code>.json`)",
    "ja": "未対応の言語コード `{0}` です。内蔵対応言語: {1}（または `~/.config/agx/locales/<code>.json` にカスタム言語パックを配置）",
    "ko": "지원하지 않는 언어 코드 `{0}`입니다. 내장 언어: {1} (또는 `~/.config/agx/locales/<code>.json`에 사용자 언어 팩 배치)",
    "es": "Código de idioma no compatible `{0}`. Idiomas integrados: {1} (o coloca un paquete en `~/.config/agx/locales/<code>.json`)",
    "fr": "Code langue non pris en charge `{0}`. Langues intégrées : {1} (ou placez un pack sous `~/.config/agx/locales/<code>.json`)",
    "de": "Nicht unterstützter Sprachcode `{0}`. Integrierte Sprachen: {1} (oder eigenes Sprachpaket unter `~/.config/agx/locales/<code>.json`)"
  },
  "主 Bearer Key:{0}  (建议仅本机管理用，给云端请用 `agx mcp-http token --ttl 30m` 签发短期令牌)": {
    "en": "Master Bearer Key:{0}  (keep for local admin only; mint short-lived cloud tokens via `agx mcp-http token --ttl 30m`)",
    "ja": "マスター Bearer キー:{0}  (ローカル管理専用推奨。クラウド用には `agx mcp-http token --ttl 30m` で短期トークンを発行)",
    "ko": "마스터 Bearer Key:{0}  (로컬 관리 전용 권장; 클라우드용은 `agx mcp-http token --ttl 30m`으로 단기 토큰 발급)",
    "es": "Clave maestra Bearer:{0}  (solo para gestión local; para la nube usa `agx mcp-http token --ttl 30m`)",
    "fr": "Clé maître Bearer :{0}  (usage admin local ; pour le cloud, créez un jeton court via `agx mcp-http token --ttl 30m`)",
    "de": "Master-Bearer-Key:{0}  (nur lokal verwenden; für Cloud-Zugriff Kurzzeit-Token per `agx mcp-http token --ttl 30m` erstellen)"
  },
  "交互选择 · 问题 {0}/{1} ({2} · 已答 {3}/{4})": {
    "en": "Interactive Choice · Question {0}/{1} ({2} · answered {3}/{4})",
    "ja": "対話選択 · 設問 {0}/{1} ({2} · 回答済 {3}/{4})",
    "ko": "대화형 선택 · 문항 {0}/{1} ({2} · 답변 {3}/{4})",
    "es": "Selección interactiva · Pregunta {0}/{1} ({2} · respondidas {3}/{4})",
    "fr": "Choix interactif · Question {0}/{1} ({2} · répondu {3}/{4})",
    "de": "Interaktive Auswahl · Frage {0}/{1} ({2} · beantwortet {3}/{4})"
  },
  "交互选择失败: {0}": {
    "en": "Interactive selection failed: {0}",
    "ja": "対話選択に失敗しました: {0}",
    "ko": "대화형 선택 실패: {0}",
    "es": "Error en la selección interactiva: {0}",
    "fr": "Échec de la sélection interactive : {0}",
    "de": "Interaktive Auswahl fehlgeschlagen: {0}"
  },
  "交互选择（共 {0} 个问题）": {
    "en": "Interactive Questionnaire ({0} questions)",
    "ja": "対話選択アンケート（全 {0} 問）",
    "ko": "대화형 설문 (총 {0}개 문항)",
    "es": "Cuestionario interactivo ({0} preguntas)",
    "fr": "Questionnaire interactif ({0} questions)",
    "de": "Interaktiver Fragebogen ({0} Fragen)"
  },
  "仅解析到非 Google 登录字段 ({0})，缺少 __Secure-1PSID / SAPISID 等核心会话 Cookie，已保护原 cookie.txt 不被覆盖。请确认从已登录的 gemini.google.com 请求执行 Copy as cURL。": {
    "en": "Parsed only non-login fields ({0}) without core Google session cookies (`__Secure-1PSID` / `SAPISID`); kept existing `cookie.txt` intact. Copy as cURL from an authenticated `gemini.google.com` request.",
    "ja": "非ログイン項目 ({0}) のみが検出され、`__Secure-1PSID` / `SAPISID` が不足しているため既存の `cookie.txt` を保護しました。ログイン済みの `gemini.google.com` リクエストで Copy as cURL を実行してください。",
    "ko": "비로그인 필드({0})만 추출되고 `__Secure-1PSID` / `SAPISID` 핵심 Cookie가 없어 기존 `cookie.txt`를 보호했습니다. 로그인된 `gemini.google.com` 요청에서 Copy as cURL을 실행하세요.",
    "es": "Solo se encontraron campos sin sesión ({0}), faltan `__Secure-1PSID` / `SAPISID`; se protegió `cookie.txt`. Usa Copy as cURL en `gemini.google.com` autenticado.",
    "fr": "Seuls des champs hors connexion ({0}) ont été trouvés sans `__Secure-1PSID` / `SAPISID` ; `cookie.txt` préservé.",
    "de": "Nur Nicht-Login-Felder ({0}) ohne `__Secure-1PSID` / `SAPISID` gefunden; bestehende `cookie.txt` geschützt."
  },
  "仍在等待剪贴板更新... ({0}s / {1}s，复制发往 gemini.google.com 的 Copy as cURL 后会自动继续)": {
    "en": "Waiting for clipboard update... ({0}s / {1}s; copy any `gemini.google.com` request via Copy as cURL to continue)",
    "ja": "クリップボードの更新を待機中... ({0}s / {1}s、`gemini.google.com` の Copy as cURL をコピーすると自動続行)",
    "ko": "클립보드 업데이트 대기 중... ({0}s / {1}s, `gemini.google.com` 요청을 Copy as cURL 하면 자동 진행)",
    "es": "Esperando actualización del portapapeles... ({0}s / {1}s; copia una petición de `gemini.google.com` como cURL)",
    "fr": "En attente du presse-papiers... ({0}s / {1}s ; copiez une requête `gemini.google.com` via Copy as cURL)",
    "de": "Warte auf Zwischenablage... ({0}s / {1}s; `gemini.google.com`-Anfrage per Copy as cURL kopieren)"
  },
  "代码块编号无效（当前共有 {0} 个代码块）。": {
    "en": "Invalid code block index ({0} code blocks available).",
    "ja": "無効なコードブロック番号です（現在 {0} 個）。",
    "ko": "유효하지 않은 코드 블록 번호입니다 (현재 총 {0}개).",
    "es": "Número de bloque de código inválido (hay {0} bloques).",
    "fr": "Numéro de bloc de code invalide ({0} blocs disponibles).",
    "de": "Ungültige Codeblock-Nummer ({0} Codeblöcke vorhanden)."
  },
  "代码块编号超出范围（可选 1-{0}）": {
    "en": "Code block index out of range (valid: 1-{0})",
    "ja": "コードブロック番号が範囲外です（1〜{0} を指定）",
    "ko": "코드 블록 번호가 범위를 벗어났습니다 (선택 가능: 1-{0})",
    "es": "Número de bloque fuera de rango (1-{0})",
    "fr": "Numéro de bloc hors limites (1-{0})",
    "de": "Codeblock-Nummer außerhalb des Bereichs (1-{0})"
  },
  "令牌 ID (JTI): {0}  (可随时用 `agx mcp-http revoke {1}` 提前吊销)": {
    "en": "Token ID (JTI): {0}  (revoke anytime via `agx mcp-http revoke {1}`)",
    "ja": "トークン ID (JTI): {0}  (`agx mcp-http revoke {1}` でいつでも即時失効可能)",
    "ko": "토큰 ID (JTI): {0}  (`agx mcp-http revoke {1}`으로 언제든 즉시 폐기 가능)",
    "es": "ID de token (JTI): {0}  (revocar en cualquier momento con `agx mcp-http revoke {1}`)",
    "fr": "ID du jeton (JTI) : {0}  (révocable à tout moment via `agx mcp-http revoke {1}`)",
    "de": "Token-ID (JTI): {0}  (jederzeit widerrufbar per `agx mcp-http revoke {1}`)"
  },
  "任务 {0} 仍在运行中，请等待完成或先调用 agx_task_cancel。": {
    "en": "Task {0} is still running; wait for completion or call `agx_task_cancel` first.",
    "ja": "タスク {0} は実行中です。完了を待つか先に `agx_task_cancel` を呼び出してください。",
    "ko": "작업 {0}이(가) 아직 실행 중입니다. 완료를 기다리거나 먼저 `agx_task_cancel`을 호출하세요.",
    "es": "La tarea {0} sigue en ejecución; espera o llama primero a `agx_task_cancel`.",
    "fr": "La tâche {0} est toujours en cours ; patientez ou appelez `agx_task_cancel`.",
    "de": "Aufgabe {0} läuft noch; Fertigstellung abwarten oder zuerst `agx_task_cancel` aufrufen."
  },
  "会话 ID: `{0}`": {
    "en": "Conversation ID: `{0}`",
    "ja": "セッション ID: `{0}`",
    "ko": "세션 ID: `{0}`",
    "es": "ID de sesión: `{0}`",
    "fr": "ID de session : `{0}`",
    "de": "Sitzungs-ID: `{0}`"
  },
  "会话坐标:    {0} | 本次已对话 {1} 轮": {
    "en": "Session:         {0} | {1} turns in this session",
    "ja": "セッション座標:  {0} | 今回 {1} ターン会話済み",
    "ko": "세션 좌표:       {0} | 이번 세션 {1}턴 대화",
    "es": "Sesión:          {0} | {1} turnos en esta sesión",
    "fr": "Session :        {0} | {1} tours dans cette session",
    "de": "Sitzung:         {0} | {1} Runden in dieser Sitzung"
  },
  "会话状态: {0}   通道: {1}   排版: {2}": {
    "en": "Session: {0}   transport: {1}   format: {2}",
    "ja": "セッション: {0}   チャネル: {1}   整形: {2}",
    "ko": "세션 상태: {0}   채널: {1}   포맷: {2}",
    "es": "Sesión: {0}   canal: {1}   formato: {2}",
    "fr": "Session : {0}   canal : {1}   format : {2}",
    "de": "Sitzung: {0}   Kanal: {1}   Format: {2}"
  },
  "传输通道 -> {0}": {
    "en": "Transport -> {0}",
    "ja": "通信チャネル -> {0}",
    "ko": "전송 채널 -> {0}",
    "es": "Canal -> {0}",
    "fr": "Canal -> {0}",
    "de": "Kanal -> {0}"
  },
  "传输通道切换为: {0}": {
    "en": "Transport channel switched to: {0}",
    "ja": "通信チャネルを切り替えました: {0}",
    "ko": "전송 채널 전환됨: {0}",
    "es": "Canal de transporte cambiado a: {0}",
    "fr": "Canal de transport basculé sur : {0}",
    "de": "Transportkanal gewechselt zu: {0}"
  },
  "使用方式:          启动 `opencode` 后输入 `/models`，直接选择 `agx · {0}`": {
    "en": "How to use:             Launch `opencode`, type `/models`, and pick `agx · {0}`",
    "ja": "使い方:                `opencode` 起動後に `/models` と入力し、`agx · {0}` を選択",
    "ko": "사용 방법:              `opencode` 실행 후 `/models`를 입력해 `agx · {0}` 직접 선택",
    "es": "Modo de uso:            Inicia `opencode`, escribe `/models` y elige `agx · {0}`",
    "fr": "Utilisation :           Lancez `opencode`, tapez `/models` et choisissez `agx · {0}`",
    "de": "Verwendung:             `opencode` starten, `/models` eingeben und `agx · {0}` wählen"
  },
  "停止 PID {0} 失败: {1}": {
    "en": "Failed to stop PID {0}: {1}"
  },
  "健康探活:           {0} (uptime={1}s, backendLoggedIn={2})": {
    "en": "Health check:          {0} (uptime={1}s, backendLoggedIn={2})",
    "ja": "ヘルスチェック:        {0} (uptime={1}s, backendLoggedIn={2})",
    "ko": "상태 점검:             {0} (uptime={1}s, backendLoggedIn={2})",
    "es": "Salud del servicio:    {0} (uptime={1}s, backendLoggedIn={2})",
    "fr": "État de santé :        {0} (uptime={1}s, backendLoggedIn={2})",
    "de": "Health-Check:          {0} (uptime={1}s, backendLoggedIn={2})"
  },
  "公网 MCP URL: {0}": {
    "en": "Public MCP URL: {0}",
    "ja": "公開 MCP URL: {0}",
    "ko": "공인 MCP URL: {0}",
    "es": "URL MCP pública: {0}",
    "fr": "URL MCP publique : {0}",
    "de": "Öffentliche MCP-URL: {0}"
  },
  "公网 Tailscale 端点:  {0}": {
    "en": "Public Tailscale URL:  {0}",
    "ja": "公開 Tailscale URL:    {0}",
    "ko": "공인 Tailscale 주소:   {0}",
    "es": "Endpoint Tailscale:    {0}",
    "fr": "URL Tailscale publ. :  {0}",
    "de": "Tailscale-Endpunkt:    {0}"
  },
  "关闭: {0}": {
    "en": "Disable: {0}",
    "ja": "停止: {0}",
    "ko": "종료: {0}",
    "es": "Apagar: {0}",
    "fr": "Couper : {0}",
    "de": "Deaktivieren: {0}"
  },
  "写入 {0} 配置失败: {1}": {
    "en": "Failed to write {0} config: {1}",
    "ja": "{0} 設定の書き込みに失敗: {1}",
    "ko": "{0} 설정 쓰기 실패: {1}",
    "es": "Error al escribir configuración de {0}: {1}",
    "fr": "Échec d'écriture de la config {0} : {1}",
    "de": "Schreiben der {0}-Konfiguration fehlgeschlagen: {1}"
  },
  "出 {0} tok": {
    "en": "out {0} tok",
    "ja": "出力 {0} tok",
    "ko": "출력 {0} tok",
    "es": "sal {0} tok",
    "fr": "sortie {0} tok",
    "de": "Ausg. {0} tok"
  },
  "出于安全策略，拒绝通过 @file 附带敏感凭据文件: {0}": {
    "en": "Refused to attach sensitive credential file via `@file` by security policy: {0}",
    "ja": "セキュリティポリシーにより、`@file` での機密認証ファイルの添付を拒否しました: {0}",
    "ko": "보안 정책에 따라 `@file`을 통한 민감 자격 증명 파일 첨부가 거부되었습니다: {0}",
    "es": "Por seguridad se rechazó adjuntar el archivo sensible mediante `@file`: {0}",
    "fr": "Refus par sécurité de joindre un fichier d'identifiants sensible via `@file` : {0}",
    "de": "Anhängen sensibler Zugangsdatendateien per `@file` aus Sicherheitsgründen verweigert: {0}"
  },
  "分享链接标题为 \"{0}\"，但在当前账号最近会话中未找到同名对话。若这是他人分享的只读快照，请先在浏览器打开该链接并点击“继续此对话”克隆到你的账号，再用 `agx list --all` 获取新 ID。": {
    "en": "Share link title is \"{0}\", but no matching conversation was found in your account's recent history. If this is someone else's read-only snapshot, open it in your browser, click 'Continue this chat' to clone it to your account, then run `agx list --all`.",
    "ja": "共有リンクのタイトルは \"{0}\" ですが、アカウントの履歴に同名会話が見つかりません。他者の読取専用スナップショットの場合はブラウザで開いて会話を続行・複製してから `agx list --all` を実行してください。",
    "ko": "공유 링크 제목은 \"{0}\"이지만 현재 계정 최근 대화에서 동일한 세션을 찾지 못했습니다. 타인의 읽기 전용 스냅샷이라면 브라우저에서 열어 대화를 내 계정으로 복제한 뒤 `agx list --all`을 실행하세요.",
    "es": "El enlace compartido se titula \"{0}\", pero no figura en tu cuenta. Si es de otro usuario, ábrelo en el navegador, clónalo a tu cuenta y usa `agx list --all`.",
    "fr": "Le lien partagé a pour titre « {0} », introuvable sur votre compte. Ouvrez-le dans le navigateur pour le cloner sur votre compte puis lancez `agx list --all`.",
    "de": "Der Share-Link hat den Titel „{0}“, wurde aber im Konto nicht gefunden. Öffnen Sie ihn im Browser, klonen Sie den Chat in Ihr Konto und nutzen Sie `agx list --all`."
  },
  "切换示例: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | 单次运行 `--lang en` | 自定义语言目录 `{0}`": {
    "en": "Examples: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | one-off `--lang en` | custom packs `{0}`",
    "ja": "切替例: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | 単発実行 `--lang en` | カスタム言語フォルダ `{0}`",
    "ko": "전환 예시: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | 1회성 `--lang en` | 사용자 언어 폴더 `{0}`",
    "es": "Ejemplos: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | una ejecución `--lang en` | paquetes personalizados `{0}`",
    "fr": "Exemples : `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | appel unique `--lang en` | packs personnalisés `{0}`",
    "de": "Beispiele: `agx lang en` | `agx lang zh-CN` | `agx lang ja` | `agx lang auto` | einmalig `--lang en` | eigene Sprachpakete `{0}`"
  },
  "加固型远程 HTTP MCP 网关已启动 ({0}:{1})": {
    "en": "Hardened remote HTTP MCP gateway started ({0}:{1})",
    "ja": "強化型リモート HTTP MCP ゲートウェイを起動しました ({0}:{1})",
    "ko": "보안 강화 원격 HTTP MCP 게이트웨이 시작됨 ({0}:{1})",
    "es": "Pasarela remota blindada HTTP MCP iniciada ({0}:{1})",
    "fr": "Passerelle distante durcie HTTP MCP démarrée ({0}:{1})",
    "de": "Gehärtetes Remote-HTTP-MCP-Gateway gestartet ({0}:{1})"
  },
  "加固型远程 HTTP MCP 网关已在后台启动 (PID={0})": {
    "en": "Hardened remote HTTP MCP gateway started in background (PID={0})",
    "ja": "強化型リモート HTTP MCP ゲートウェイをバックグラウンドで起動しました (PID={0})",
    "ko": "보안 강화 원격 HTTP MCP 게이트웨이가 백그라운드에서 시작되었습니다 (PID={0})",
    "es": "Pasarela remota blindada HTTP MCP iniciada en segundo plano (PID={0})",
    "fr": "Passerelle distante durcie HTTP MCP démarrée en arrière-plan (PID={0})",
    "de": "Gehärtetes Remote-HTTP-MCP-Gateway im Hintergrund gestartet (PID={0})"
  },
  "加载目标会话失败: {0}": {
    "en": "Failed to load conversation: {0}",
    "ja": "対象セッションの読込に失敗: {0}",
    "ko": "대상 세션 불러오기 실패: {0}",
    "es": "Error al cargar sesión: {0}",
    "fr": "Échec du chargement de la session : {0}",
    "de": "Sitzung konnte nicht geladen werden: {0}"
  },
  "单 URL 接入串: {0}": {
    "en": "Single-URL endpoint: {0}",
    "ja": "単一接続 URL: {0}",
    "ko": "단일 연결 URL: {0}",
    "es": "URL única de conexión: {0}",
    "fr": "URL unique de connexion : {0}",
    "de": "Einzel-Verbindungs-URL: {0}"
  },
  "单次上游请求超时秒数（默认读取 network.stream_timeout 或 {0}）": {
    "en": "Per-request upstream timeout in seconds (defaults to `network.stream_timeout` or {0})",
    "ja": "単一上流リクエストのタイムアウト秒数（既定は `network.stream_timeout` または {0}）",
    "ko": "단일 업스트림 요청 타임아웃 초 (기본값: `network.stream_timeout` 또는 {0})",
    "es": "Tiempo límite por petición upstream en segundos (por defecto `network.stream_timeout` o {0})",
    "fr": "Délai max par requête amont en secondes (défaut : `network.stream_timeout` ou {0})",
    "de": "Upstream-Timeout pro Anfrage in Sekunden (Standard: `network.stream_timeout` oder {0})"
  },
  "历史 #{0}": {
    "en": "History #{0}",
    "ja": "履歴 #{0}",
    "ko": "기록 #{0}",
    "es": "Historial #{0}",
    "fr": "Historique #{0}",
    "de": "Verlauf #{0}"
  },
  "历史记录 #{0}": {
    "en": "History #{0}",
    "ja": "履歴 #{0}",
    "ko": "기록 #{0}",
    "es": "Historial #{0}",
    "fr": "Historique #{0}",
    "de": "Verlauf #{0}"
  },
  "发现候选会话: {0} / {1} ({2}{3}, {4} 个键)，正在验证同步...": {
    "en": "Found candidate session: {0} / {1} ({2}{3}, {4} keys); verifying & syncing...",
    "ja": "候補セッションを検出: {0} / {1} ({2}{3}, {4} キー)、検証・同期中...",
    "ko": "후보 세션 발견: {0} / {1} ({2}{3}, {4}개 키), 검증 및 동기화 중...",
    "es": "Sesión candidata detectada: {0} / {1} ({2}{3}, {4} claves); verificando...",
    "fr": "Session candidate trouvée : {0} / {1} ({2}{3}, {4} clés) ; vérification...",
    "de": "Kandidatensitzung gefunden: {0} / {1} ({2}{3}, {4} Schlüssel); wird geprüft..."
  },
  "发送停止信号失败: {0}": {
    "en": "Failed to send stop signal: {0}"
  },
  "可选操作: {0}": {
    "en": "Available actions: {0}",
    "ja": "選択可能な操作: {0}",
    "ko": "가능한 작업: {0}",
    "es": "Acciones disponibles: {0}",
    "fr": "Actions disponibles : {0}",
    "de": "Verfügbare Aktionen: {0}"
  },
  "可选操作: {0}  (Ctrl+P 或 /pick 选择)": {
    "en": "Available actions: {0}  (Ctrl+P or `/pick` to choose)",
    "ja": "選択可能な操作: {0}  (Ctrl+P または `/pick` で選択)",
    "ko": "가능한 작업: {0}  (Ctrl+P 또는 `/pick`으로 선택)",
    "es": "Acciones disponibles: {0}  (Ctrl+P o `/pick` para elegir)",
    "fr": "Actions disponibles : {0}  (Ctrl+P ou `/pick` pour choisir)",
    "de": "Verfügbare Aktionen: {0}  (Ctrl+P oder `/pick` zum Wählen)"
  },
  "同步失败: {0}": {
    "en": "Sync failed: {0}",
    "ja": "同期に失敗しました: {0}",
    "ko": "동기화 실패: {0}",
    "es": "Error de sincronización: {0}",
    "fr": "Échec de synchronisation : {0}",
    "de": "Synchronisierung fehlgeschlagen: {0}"
  },
  "同步时间: {0}": {
    "en": "Synced at: {0}",
    "ja": "同期日時: {0}",
    "ko": "동기화 시각: {0}",
    "es": "Sincronizado: {0}",
    "fr": "Synchronisé le : {0}",
    "de": "Synchronisiert: {0}"
  },
  "后台 Vertex 网关启动失败，请检查日志: {0}": {
    "en": "Background Vertex gateway failed to start; check log: {0}",
    "ja": "バックグラウンド Vertex ゲートウェイの起動に失敗しました。ログを確認してください: {0}",
    "ko": "백그라운드 Vertex 게이트웨이 시작 실패; 로그를 확인하세요: {0}",
    "es": "Error al iniciar la pasarela Vertex en segundo plano; revisa el log: {0}",
    "fr": "Échec du démarrage de la passerelle Vertex ; vérifiez le journal : {0}",
    "de": "Start des Hintergrund-Vertex-Gateways fehlgeschlagen; Log prüfen: {0}"
  },
  "后台守护模式 (--daemon) 需要固定端口 (1-65535)，不支持 --port {0}。": {
    "en": "Background daemon mode (`--daemon`) requires a fixed port (1-65535); `--port {0}` is not supported."
  },
  "后台进程 PID:        {0}": {
    "en": "Daemon PID:            {0}",
    "ja": "デーモン PID:          {0}",
    "ko": "백그라운드 PID:        {0}",
    "es": "PID en 2º plano:       {0}",
    "fr": "PID démon :            {0}",
    "de": "Hintergrund-PID:       {0}"
  },
  "响应片段: {0}": {
    "en": "Response snippet: {0}"
  },
  "在 {0} 中未检测到已登录的 Google 会话 Cookie。": {
    "en": "No signed-in Google session cookies detected in {0}.",
    "ja": "{0} 内にログイン済みの Google セッション Cookie が見つかりませんでした。",
    "ko": "{0}에서 로그인된 Google 세션 Cookie가 감지되지 않았습니다.",
    "es": "No se detectaron cookies de sesión activa de Google en {0}.",
    "fr": "Aucun cookie de session Google connecté détecté dans {0}.",
    "de": "Keine angemeldeten Google-Sitzungs-Cookies in {0} gefunden."
  },
  "守护进程启动失败: {0}": {
    "en": "Daemon failed to start: {0}",
    "ja": "デーモンの起動に失敗しました: {0}",
    "ko": "데몬 시작 실패: {0}",
    "es": "Error al iniciar el demonio: {0}",
    "fr": "Échec du démarrage du démon : {0}",
    "de": "Daemon-Start fehlgeschlagen: {0}"
  },
  "安全策略:     只读模式={0} | URL传参={1} | 空闲熔断={2} 分钟": {
    "en": "Security:     readonly={0} | query-token={1} | idle-cutoff={2} min",
    "ja": "セキュリティ: 読取専用={0} | URLトークン={1} | アイドル停止={2} 分",
    "ko": "보안 정책:    읽기전용={0} | URL토큰={1} | 유휴차단={2}분",
    "es": "Seguridad:    solo-lectura={0} | token-URL={1} | corte-inactivo={2} min",
    "fr": "Sécurité :    lecture-seule={0} | jeton-URL={1} | arrêt-inactif={2} min",
    "de": "Sicherheit:   Readonly={0} | URL-Token={1} | Idle-Stopp={2} Min."
  },
  "安全策略拦截: 当前令牌或远程网关处于只读模式 (readonly)，禁止调用写操作工具 `{0}`。": {
    "en": "Blocked by security policy: current token or remote gateway is in `readonly` mode; write tool `{0}` is not permitted.",
    "ja": "セキュリティポリシー遮断: トークンまたはゲートウェイが `readonly` モードのため、書込ツール `{0}` は呼び出せません。",
    "ko": "보안 정책 차단: 현재 토큰 또는 게이트웨이가 `readonly` 모드이므로 쓰기 도구 `{0}` 호출이 금지됩니다.",
    "es": "Bloqueado por seguridad: el token o pasarela está en modo `readonly`; la herramienta `{0}` no está permitida.",
    "fr": "Bloqué par sécurité : jeton ou passerelle en mode `readonly` ; outil d'écriture `{0}` interdit.",
    "de": "Durch Sicherheitsrichtlinie blockiert: Token oder Gateway ist im `readonly`-Modus; Schreib-Tool `{0}` verweigert."
  },
  "安全警告: 当前监听非回环地址 {0}:{1}，建议仅监听 127.0.0.1 并经 Tailscale Funnel 暴露 HTTPS。": {
    "en": "Security warning: listening on non-loopback {0}:{1}; bind to 127.0.0.1 and expose HTTPS via Tailscale Funnel instead.",
    "ja": "セキュリティ警告: 非ループバック {0}:{1} で待受中です。127.0.0.1 に限定し Tailscale Funnel 経由での HTTPS 公開を推奨します。",
    "ko": "보안 경고: 비루프백 {0}:{1}에서 리스닝 중입니다. 127.0.0.1만 바인딩하고 Tailscale Funnel로 HTTPS 노출을 권장합니다.",
    "es": "Advertencia de seguridad: escuchando en {0}:{1} no loopback; se recomienda usar 127.0.0.1 con Tailscale Funnel.",
    "fr": "Alerte sécurité : écoute hors loopback sur {0}:{1} ; préférez 127.0.0.1 exposé via Tailscale Funnel.",
    "de": "Sicherheitswarnung: Lauscht auf Nicht-Loopback {0}:{1}; besser nur 127.0.0.1 binden und Tailscale Funnel nutzen."
  },
  "安全防线: 192-bit 隐藏路径 | HMAC 限时令牌 | Fail2Ban({0}次/{1}m封禁) | Origin 隔离 | 只读={2} | 空闲熔断={3}m": {
    "en": "Defenses: 192-bit secret path | HMAC TTL tokens | Fail2Ban({0}x/{1}m ban) | Origin isolation | readonly={2} | idle-cutoff={3}m",
    "ja": "防御機能: 192-bit 隠しパス | HMAC 期限トークン | Fail2Ban({0}回/{1}m遮断) | Origin 分離 | 読取専用={2} | 自動停止={3}m",
    "ko": "보안 방어선: 192비트 비밀 경로 | HMAC 단기 토큰 | Fail2Ban({0}회/{1}m 차단) | Origin 격리 | 읽기전용={2} | 유휴차단={3}m",
    "es": "Defensas: ruta oculta 192-bit | tokens HMAC | Fail2Ban({0}x/{1}m) | aislamiento Origin | readonly={2} | corte={3}m",
    "fr": "Défenses : chemin 192-bit | jetons HMAC | Fail2Ban({0}x/{1}m) | isolation Origin | readonly={2} | arrêt={3}m",
    "de": "Schutz: 192-Bit-Geheimpfad | HMAC-Tokens | Fail2Ban({0}x/{1}m Sperre) | Origin-Schutz | Readonly={2} | Idle={3}m"
  },
  "实时会话/封禁: 活跃会话={0} | 当前封禁IP={1}": {
    "en": "Live sessions/bans: active={0} | banned IPs={1}",
    "ja": "リアルタイム状態: アクティブ={0} | 遮断中IP={1}",
    "ko": "실시간 세션/차단: 활성 세션={0} | 차단된 IP={1}",
    "es": "Sesiones/bloqueos: activas={0} | IPs bloqueadas={1}",
    "fr": "Sessions/blocages : actives={0} | IP bannies={1}",
    "de": "Sitzungen/Sperren: aktiv={0} | gesperrte IPs={1}"
  },
  "导出失败: {0}": {
    "en": "Export failed: {0}",
    "ja": "エクスポート失敗: {0}",
    "ko": "내보내기 실패: {0}",
    "es": "Error al exportar: {0}",
    "fr": "Échec de l'exportation : {0}",
    "de": "Export fehlgeschlagen: {0}"
  },
  "导出时间: {0}": {
    "en": "Exported at: {0}",
    "ja": "出力日時: {0}",
    "ko": "내보낸 시각: {0}",
    "es": "Fecha de exportación: {0}",
    "fr": "Exporté le : {0}",
    "de": "Exportiert am: {0}"
  },
  "已为 Claude Code 安装 `gemini-web*` Subagent 与下拉斜杠菜单 ({0} 个文件)": {
    "en": "Installed `gemini-web*` Subagents and slash dropdown commands for Claude Code ({0} files)",
    "ja": "Claude Code 用に `gemini-web*` Subagent とスラッシュメニューを導入しました ({0} ファイル)",
    "ko": "Claude Code용 `gemini-web*` Subagent 및 슬래시 드롭다운 메뉴 설치 완료 ({0}개 파일)",
    "es": "Instalados Subagents `gemini-web*` y comandos desplegables para Claude Code ({0} archivos)",
    "fr": "Subagents `gemini-web*` et menus slash installés pour Claude Code ({0} fichiers)",
    "de": "`gemini-web*`-Subagents und Slash-Menüs für Claude Code installiert ({0} Dateien)"
  },
  "已从 Antigravity 卸载插件 `{0}`。": {
    "en": "Uninstalled plugin `{0}` from Antigravity.",
    "ja": "Antigravity からプラグイン `{0}` を削除しました。",
    "ko": "Antigravity에서 플러그인 `{0}`을(를) 제거했습니다.",
    "es": "Plugin `{0}` desinstalado de Antigravity.",
    "fr": "Extension `{0}` désinstallée d'Antigravity.",
    "de": "Plugin `{0}` aus Antigravity entfernt."
  },
  "已从 {0} 移除 agx 模型提供商配置。": {
    "en": "Removed agx model provider configuration from {0}.",
    "ja": "{0} から agx モデルプロバイダ設定を削除しました。",
    "ko": "{0}에서 agx 모델 제공자 설정을 제거했습니다.",
    "es": "Configuración del proveedor agx eliminada de {0}.",
    "fr": "Configuration du fournisseur agx retirée de {0}.",
    "de": "agx-Modellprovider-Konfiguration aus {0} entfernt."
  },
  "已优雅停止后台 HTTP MCP 网关 (PID={0})。": {
    "en": "Gracefully stopped background HTTP MCP gateway (PID={0}).",
    "ja": "バックグラウンド HTTP MCP ゲートウェイを安全に停止しました (PID={0})。",
    "ko": "백그라운드 HTTP MCP 게이트웨이를 안전하게 중지했습니다 (PID={0}).",
    "es": "Pasarela HTTP MCP en segundo plano detenida limpiamente (PID={0}).",
    "fr": "Passerelle HTTP MCP d'arrière-plan arrêtée proprement (PID={0}).",
    "de": "Hintergrund-HTTP-MCP-Gateway sauber gestoppt (PID={0})."
  },
  "已停止后台 Vertex 网关 (PID={0})": {
    "en": "Stopped background Vertex gateway (PID={0})",
    "ja": "バックグラウンド Vertex ゲートウェイを停止しました (PID={0})",
    "ko": "백그라운드 Vertex 게이트웨이를 중지했습니다 (PID={0})",
    "es": "Pasarela Vertex en segundo plano detenida (PID={0})",
    "fr": "Passerelle Vertex d'arrière-plan arrêtée (PID={0})",
    "de": "Hintergrund-Vertex-Gateway gestoppt (PID={0})"
  },
  "已内联本地文件: {0}": {
    "en": "Inlined local files: {0}",
    "ja": "ローカルファイルを添付: {0}",
    "ko": "인라인 첨부된 로컬 파일: {0}",
    "es": "Archivos locales adjuntos: {0}",
    "fr": "Fichiers locaux inclus : {0}",
    "de": "Eingebettete lokale Dateien: {0}"
  },
  "已写入环境: {0} (0600)": {
    "en": "Saved env file: {0} (0600)",
    "ja": "環境ファイルを保存: {0} (0600)",
    "ko": "환경 파일 저장됨: {0} (0600)",
    "es": "Archivo de entorno guardado: {0} (0600)",
    "fr": "Fichier env enregistré : {0} (0600)",
    "de": "Umgebungsdatei gespeichert: {0} (0600)"
  },
  "已写入缓存: {0} (0600)": {
    "en": "Saved state cache: {0} (0600)",
    "ja": "キャッシュを保存: {0} (0600)",
    "ko": "캐시 저장됨: {0} (0600)",
    "es": "Caché guardada: {0} (0600)",
    "fr": "Cache enregistré : {0} (0600)",
    "de": "Cache gespeichert: {0} (0600)"
  },
  "已写入配置 `{0}` = {1} ({2}, 0600)": {
    "en": "Saved config `{0}` = {1} ({2}, 0600)",
    "ja": "設定を保存しました `{0}` = {1} ({2}, 0600)",
    "ko": "설정 저장 완료 `{0}` = {1} ({2}, 0600)",
    "es": "Configuración guardada `{0}` = {1} ({2}, 0600)",
    "fr": "Configuration enregistrée `{0}` = {1} ({2}, 0600)",
    "de": "Konfiguration gespeichert `{0}` = {1} ({2}, 0600)"
  },
  "已出 {0} tok ({1}s)": {
    "en": "out {0} tok ({1}s)",
    "ja": "出力 {0} tok ({1}s)",
    "ko": "출력 {0} tok ({1}s)",
    "es": "sal {0} tok ({1}s)",
    "fr": "sortie {0} tok ({1}s)",
    "de": "Ausg. {0} tok ({1}s)"
  },
  "已切换 effort -> {0}": {
    "en": "Switched effort -> {0}",
    "ja": "effort を切替 -> {0}",
    "ko": "effort 전환됨 -> {0}",
    "es": "Effort cambiado -> {0}",
    "fr": "Effort changé -> {0}",
    "de": "Effort gewechselt -> {0}"
  },
  "已切换 effort -> {0} ({1})": {
    "en": "Switched effort -> {0} ({1})",
    "ja": "effort を切替 -> {0} ({1})",
    "ko": "effort 전환됨 -> {0} ({1})",
    "es": "Effort cambiado -> {0} ({1})",
    "fr": "Effort changé -> {0} ({1})",
    "de": "Effort gewechselt -> {0} ({1})"
  },
  "已切换 effort 为 {0} {1}": {
    "en": "Switched effort to {0} {1}",
    "ja": "effort を {0} に切り替えました {1}",
    "ko": "effort를 {0}(으)로 전환했습니다 {1}",
    "es": "Effort cambiado a {0} {1}",
    "fr": "Effort changé en {0} {1}",
    "de": "Effort gewechselt zu {0} {1}"
  },
  "已切换模型 -> {0}": {
    "en": "Switched model -> {0}",
    "ja": "モデルを切替 -> {0}",
    "ko": "모델 전환됨 -> {0}",
    "es": "Modelo cambiado -> {0}",
    "fr": "Modèle changé -> {0}",
    "de": "Modell gewechselt -> {0}"
  },
  "已切换模型为 {0} {1}": {
    "en": "Switched model to {0} {1}",
    "ja": "モデルを {0} に切り替えました {1}",
    "ko": "모델을 {0}(으)로 전환했습니다 {1}",
    "es": "Modelo cambiado a {0} {1}",
    "fr": "Modèle changé en {0} {1}",
    "de": "Modell gewechselt zu {0} {1}"
  },
  "已切换界面语言为 {0} ({1}) ({2})": {
    "en": "Switched UI language to {0} ({1}) ({2})",
    "ja": "表示言語を {0} ({1}) に切り替えました ({2})",
    "ko": "인터페이스 언어를 {0} ({1})(으)로 전환했습니다 ({2})",
    "es": "Idioma de la interfaz cambiado a {0} ({1}) ({2})",
    "fr": "Langue de l'interface définie sur {0} ({1}) ({2})",
    "de": "Oberflächensprache gewechselt zu {0} ({1}) ({2})"
  },
  "已创建新 Vertex API Key ({0} / {1})": {
    "en": "Created new Vertex API key ({0} / {1})",
    "ja": "新しい Vertex API キーを作成しました ({0} / {1})",
    "ko": "새 Vertex API Key 생성됨 ({0} / {1})",
    "es": "Nueva clave API Vertex creada ({0} / {1})",
    "fr": "Nouvelle clé API Vertex créée ({0} / {1})",
    "de": "Neuer Vertex-API-Key erstellt ({0} / {1})"
  },
  "已创建新 Vertex API Key ({0} / {1}):": {
    "en": "Created new Vertex API key ({0} / {1}):",
    "ja": "新しい Vertex API キーを作成しました ({0} / {1}):",
    "ko": "새 Vertex API Key 생성됨 ({0} / {1}):",
    "es": "Nueva clave API Vertex creada ({0} / {1}):",
    "fr": "Nouvelle clé API Vertex créée ({0} / {1}) :",
    "de": "Neuer Vertex-API-Key erstellt ({0} / {1}):"
  },
  "已加载 {0} 条网页历史会话{1}，用 ↑/↓ 滚选或直接打字过滤，Enter 接续": {
    "en": "Loaded {0} Gemini Web sessions{1}; use ↑/↓ or type to filter, Enter to resume",
    "ja": "{0} 件の Web 履歴を読み込みました{1}。↑/↓ で選択または入力して検索、Enter で再開",
    "ko": "웹 대화 기록 {0}개 로드됨{1}; ↑/↓ 선택 또는 입력해 필터링, Enter로 이어하기",
    "es": "Cargadas {0} sesiones web{1}; usa ↑/↓ o escribe para filtrar, Enter para retomar",
    "fr": "{0} sessions web chargées{1} ; ↑/↓ ou tapez pour filtrer, Entrée pour reprendre",
    "de": "{0} Web-Sitzungen geladen{1}; ↑/↓ oder tippen zum Filtern, Enter zum Fortsetzen"
  },
  "已加载 {0} 轮历史对话，触控板/滚轮/↑↓ 可随时上下滚动回看": {
    "en": "Loaded {0} historical turns; use trackpad/wheel/↑↓ anytime to scroll through history",
    "ja": "{0} ターンの履歴を読み込みました。トラックパッド/ホイール/↑↓ でスクロール閲覧できます",
    "ko": "이전 대화 {0}턴을 불러왔습니다. 트랙패드/휠/↑↓로 언제든 위아래로 스크롤할 수 있습니다",
    "es": "Cargados {0} turnos históricos; usa trackpad/rueda/↑↓ para desplazarte",
    "fr": "{0} tours chargés ; utilisez le pavé tactile/molette/↑↓ pour défiler",
    "de": "{0} Verlaufsrunden geladen; jederzeit mit Trackpad/Mausrad/↑↓ durchblättern"
  },
  "已吊销 API Key: {0} ({1})": {
    "en": "Revoked API key: {0} ({1})",
    "ja": "API キーを失効させました: {0} ({1})",
    "ko": "API Key 폐기 완료: {0} ({1})",
    "es": "Clave API revocada: {0} ({1})",
    "fr": "Clé API révoquée : {0} ({1})",
    "de": "API-Key widerrufen: {0} ({1})"
  },
  "已吊销子令牌 JTI={0}（实时热生效）。": {
    "en": "Revoked child token JTI={0} (effective immediately).",
    "ja": "サブトークン JTI={0} を失効させました（即時反映）。",
    "ko": "하위 토큰 JTI={0} 폐기 완료 (즉시 반영됨).",
    "es": "Subtoken JTI={0} revocado (efecto inmediato).",
    "fr": "Sous-jeton JTI={0} révoqué (effet immédiat).",
    "de": "Sub-Token JTI={0} widerrufen (sofort wirksam)."
  },
  "已复制代码块 #{0} ({1}, {2} 字符)": {
    "en": "Copied code block #{0} ({1}, {2} chars)",
    "ja": "コードブロック #{0} をコピーしました ({1}, {2} 文字)",
    "ko": "코드 블록 #{0} 복사됨 ({1}, {2}자)",
    "es": "Bloque de código #{0} copiado ({1}, {2} caracteres)",
    "fr": "Bloc de code #{0} copié ({1}, {2} caractères)",
    "de": "Codeblock #{0} kopiert ({1}, {2} Zeichen)"
  },
  "已复制最近一次助手回复 ({0} 字符){1}": {
    "en": "Copied latest assistant reply ({0} chars){1}",
    "ja": "直近のアシスタント回答をコピーしました ({0} 文字){1}",
    "ko": "최근 어시스턴트 응답 복사됨 ({0}자){1}",
    "es": "Última respuesta copiada ({0} caracteres){1}",
    "fr": "Dernière réponse copiée ({0} caractères){1}",
    "de": "Letzte Antwort kopiert ({0} Zeichen){1}"
  },
  "已复制最近一次助手回复到剪贴板 ({0} 字符){1}": {
    "en": "Copied latest assistant reply to clipboard ({0} chars){1}",
    "ja": "直近のアシスタント回答をクリップボードにコピーしました ({0} 文字){1}",
    "ko": "최근 어시스턴트 응답을 클립보드에 복사했습니다 ({0}자){1}",
    "es": "Última respuesta copiada al portapapeles ({0} caracteres){1}",
    "fr": "Dernière réponse copiée dans le presse-papiers ({0} caractères){1}",
    "de": "Letzte Antwort in die Zwischenablage kopiert ({0} Zeichen){1}"
  },
  "已安装并启用 Antigravity 插件 `{0}`（下拉直选: {1} · 底层走轻量 Subagent 转发）": {
    "en": "Installed and enabled Antigravity plugin `{0}` (dropdown items: {1} · powered by lightweight Subagent relay)",
    "ja": "Antigravity プラグイン `{0}` を導入・有効化しました（ドロップダウン: {1} · 軽量 Subagent 転送）",
    "ko": "Antigravity 플러그인 `{0}` 설치 및 활성화 완료 (드롭다운: {1} · 경량 Subagent 전달)",
    "es": "Plugin Antigravity `{0}` instalado y habilitado (menú: {1} · reenvío Subagent ligero)",
    "fr": "Extension Antigravity `{0}` installée et activée (menu : {1} · relais Subagent léger)",
    "de": "Antigravity-Plugin `{0}` installiert und aktiviert (Dropdown: {1} · leichtgewichtiges Subagent-Relay)"
  },
  "已完整加载最近 {0} 轮历史对话（直接用触控板/滚轮或 ↑/↓ 向上滚动回看{1}）": {
    "en": "Loaded {0} recent conversation turns (scroll up via trackpad/wheel or ↑/↓{1})",
    "ja": "直近 {0} ターンの会話履歴を読み込みました（トラックパッド/ホイールまたは ↑/↓ でスクロール{1}）",
    "ko": "최근 {0}턴의 대화 기록을 모두 불러왔습니다 (트랙패드/휠 또는 ↑/↓로 위로 스크롤{1})",
    "es": "Cargados los últimos {0} turnos (desplaza hacia arriba con trackpad/rueda o ↑/↓{1})",
    "fr": "{0} derniers tours chargés (défilez vers le haut au pavé tactile/molette ou ↑/↓{1})",
    "de": "Letzte {0} Gesprächsrunden geladen (per Trackpad/Mausrad oder ↑/↓ nach oben scrollen{1})"
  },
  "已定位历史会话: {0}{1}": {
    "en": "Resolved historical conversation: {0}{1}",
    "ja": "履歴セッションを特定しました: {0}{1}",
    "ko": "이전 대화 세션 확인됨: {0}{1}",
    "es": "Conversación histórica localizada: {0}{1}",
    "fr": "Session historique localisée : {0}{1}",
    "de": "Historische Sitzung gefunden: {0}{1}"
  },
  "已导出 {0} 轮对话到: {1}": {
    "en": "Exported {0} conversation turns to: {1}",
    "ja": "{0} ターンの会話をエクスポートしました: {1}",
    "ko": "{0}턴의 대화를 내보냈습니다: {1}",
    "es": "Exportados {0} turnos de conversación a: {1}",
    "fr": "{0} tours de conversation exportés vers : {1}",
    "de": "{0} Gesprächsrunden exportiert nach: {1}"
  },
  "已导出 {0} 轮对话至: {1}": {
    "en": "Exported {0} conversation turns to: {1}",
    "ja": "{0} ターンの会話を出力しました: {1}",
    "ko": "{0}턴의 대화를 내보냈습니다: {1}",
    "es": "Exportados {0} turnos de conversación a: {1}",
    "fr": "{0} tours de conversation exportés vers : {1}",
    "de": "{0} Gesprächsrunden exportiert nach: {1}"
  },
  "已导出至 {0}": {
    "en": "Exported to {0}",
    "ja": "{0} にエクスポートしました",
    "ko": "{0}에 내보냄",
    "es": "Exportado a {0}",
    "fr": "Exporté vers {0}",
    "de": "Exportiert nach {0}"
  },
  "已导出语言包模板 ({0} 条文案): {1}": {
    "en": "Exported language pack template ({0} entries): {1}",
    "ja": "言語パックテンプレートを出力しました ({0} 件): {1}",
    "ko": "언어 팩 템플릿을 내보냈습니다 ({0}개 항목): {1}",
    "es": "Plantilla de paquete de idioma exportada ({0} entradas): {1}",
    "fr": "Modèle de pack de langue exporté ({0} entrées) : {1}",
    "de": "Sprachpaket-Vorlage exportiert ({0} Einträge): {1}"
  },
  "已将 agx 模型列表写入 {0} (原文件已备份至 {1})": {
    "en": "Wrote agx model list to {0} (original backed up to {1})",
    "ja": "agx モデル一覧を {0} に書き込みました（元ファイルを {1} にバックアップ済み）",
    "ko": "agx 모델 목록을 {0}에 기록했습니다 (원본은 {1}에 백업됨)",
    "es": "Lista de modelos agx escrita en {0} (copia de seguridad en {1})",
    "fr": "Liste des modèles agx écrite dans {0} (sauvegarde sous {1})",
    "de": "agx-Modellliste in {0} geschrieben (Original gesichert unter {1})"
  },
  "已将 agx 模型列表写入 {0}{1}": {
    "en": "Wrote agx model list to {0}{1}",
    "ja": "agx モデル一覧を {0} に書き込みました{1}",
    "ko": "agx 모델 목록을 {0}에 기록했습니다{1}",
    "es": "Lista de modelos agx escrita en {0}{1}",
    "fr": "Liste des modèles agx écrite dans {0}{1}",
    "de": "agx-Modellliste in {0} geschrieben{1}"
  },
  "已持久化为全局默认: 模型={0} | effort={1} | mode={2}": {
    "en": "Saved as global defaults: model={0} | effort={1} | mode={2}",
    "ja": "グローバル既定として保存しました: モデル={0} | effort={1} | mode={2}",
    "ko": "전역 기본값으로 저장됨: 모델={0} | effort={1} | mode={2}",
    "es": "Guardado como predeterminado global: modelo={0} | effort={1} | mode={2}",
    "fr": "Enregistré par défaut : modèle={0} | effort={1} | mode={2}",
    "de": "Als globaler Standard gespeichert: Modell={0} | effort={1} | mode={2}"
  },
  "已按当前账号可用模型生成插件包目录: {0}": {
    "en": "Generated plugin bundle directory tailored to account's available models: {0}",
    "ja": "アカウントの利用可能モデルに合わせてプラグインディレクトリを生成しました: {0}",
    "ko": "현재 계정 사용 가능 모델에 맞춰 플러그인 디렉터리를 생성했습니다: {0}",
    "es": "Directorio del plugin generado según los modelos de la cuenta: {0}",
    "fr": "Dossier d'extension généré selon les modèles disponibles du compte : {0}",
    "de": "Plugin-Verzeichnis passend zu den Kontomodellen erstellt: {0}"
  },
  "已捕获包含 Google 登录态的 Cookie（共 {0} 个键），正在保存并同步配置...": {
    "en": "Captured authenticated Google cookies ({0} keys); saving and syncing configuration...",
    "ja": "Google ログイン状態を含む Cookie（計 {0} キー）を取得しました。保存・同期中...",
    "ko": "Google 로그인 세션이 포함된 Cookie(총 {0}개 키) 캡처 완료; 저장 및 동기화 중...",
    "es": "Cookies de sesión Google capturadas ({0} claves); guardando y sincronizando...",
    "fr": "Cookies Google connectés capturés ({0} clés) ; sauvegarde et synchronisation...",
    "de": "Google-Login-Cookies erfasst ({0} Schlüssel); wird gespeichert und synchronisiert..."
  },
  "已接续会话: {0}{1} ({2} 轮历史)": {
    "en": "Resumed conversation: {0}{1} ({2} turns)",
    "ja": "セッションを再開しました: {0}{1} ({2} ターン履歴)",
    "ko": "세션 이어하기 완료: {0}{1} ({2}턴 기록)",
    "es": "Conversación retomada: {0}{1} ({2} turnos)",
    "fr": "Session reprise : {0}{1} ({2} tours)",
    "de": "Sitzung fortgesetzt: {0}{1} ({2} Runden)"
  },
  "已接续历史会话 {0}{1}": {
    "en": "Resumed Conversation {0}{1}",
    "ja": "履歴セッションを再開しました {0}{1}",
    "ko": "이전 대화 세션 이어하기 {0}{1}",
    "es": "Conversación histórica retomada {0}{1}",
    "fr": "Session historique reprise {0}{1}",
    "de": "Historische Sitzung fortgesetzt {0}{1}"
  },
  "已接续最近会话: {0}": {
    "en": "Resumed latest session: {0}",
    "ja": "直近セッションを再開しました: {0}",
    "ko": "최근 세션 이어하기: {0}",
    "es": "Última sesión retomada: {0}",
    "fr": "Dernière session reprise : {0}",
    "de": "Letzte Sitzung fortgesetzt: {0}"
  },
  "已清空自定义覆盖项，恢复全部自适应默认配置 ({0})": {
    "en": "Cleared all custom overrides and restored adaptive defaults ({0})",
    "ja": "カスタム上書き設定をすべてクリアし、自動適応の既定設定に戻しました ({0})",
    "ko": "사용자 지정 재정의를 모두 지우고 적응형 기본 설정으로 복원했습니다 ({0})",
    "es": "Valores personalizados borrados; restaurada la configuración adaptativa ({0})",
    "fr": "Surcharges personnalisées effacées ; valeurs adaptatives rétablies ({0})",
    "de": "Alle benutzerdefinierten Werte gelöscht; adaptive Standardwerte wiederhergestellt ({0})"
  },
  "已生成 AIzaSy 兼容 Key ({0})": {
    "en": "Generated AIzaSy-compatible key ({0})",
    "ja": "AIzaSy 互換キーを生成しました ({0})",
    "ko": "AIzaSy 호환 키 생성됨 ({0})",
    "es": "Clave compatible AIzaSy generada ({0})",
    "fr": "Clé compatible AIzaSy générée ({0})",
    "de": "AIzaSy-kompatibler Key erzeugt ({0})"
  },
  "已生成新 Vertex API Key ({0} / {1})": {
    "en": "Generated new Vertex API key ({0} / {1})",
    "ja": "新しい Vertex API キーを生成しました ({0} / {1})",
    "ko": "새 Vertex API Key 생성됨 ({0} / {1})",
    "es": "Nueva clave API Vertex generada ({0} / {1})",
    "fr": "Nouvelle clé API Vertex générée ({0} / {1})",
    "de": "Neuer Vertex-API-Key erzeugt ({0} / {1})"
  },
  "已生成新 Vertex API Key ({0} / {1}):": {
    "en": "Generated new Vertex API key ({0} / {1}):",
    "ja": "新しい Vertex API キーを生成しました ({0} / {1}):",
    "ko": "새 Vertex API Key 생성됨 ({0} / {1}):",
    "es": "Nueva clave API Vertex generada ({0} / {1}):",
    "fr": "Nouvelle clé API Vertex générée ({0} / {1}) :",
    "de": "Neuer Vertex-API-Key erzeugt ({0} / {1}):"
  },
  "已生成默认用户配置文件: {0} (权限 0600)": {
    "en": "Generated default user config file: {0} (mode 0600)",
    "ja": "既定のユーザー設定ファイルを生成しました: {0} (権限 0600)",
    "ko": "기본 사용자 설정 파일을 생성했습니다: {0} (권한 0600)",
    "es": "Archivo de configuración por defecto generado: {0} (permisos 0600)",
    "fr": "Fichier de configuration par défaut généré : {0} (permissions 0600)",
    "de": "Standard-Benutzerkonfiguration erstellt: {0} (Modus 0600)"
  },
  "已移除 Claude Code `gemini-web*` / `gemini-mcp*` 文件 ({0} 个)": {
    "en": "Removed Claude Code `gemini-web*` / `gemini-mcp*` files ({0} files)",
    "ja": "Claude Code の `gemini-web*` / `gemini-mcp*` ファイルを削除しました ({0} 個)",
    "ko": "Claude Code `gemini-web*` / `gemini-mcp*` 파일 제거됨 ({0}개)",
    "es": "Archivos `gemini-web*` / `gemini-mcp*` de Claude Code eliminados ({0})",
    "fr": "Fichiers Claude Code `gemini-web*` / `gemini-mcp*` supprimés ({0})",
    "de": "Claude-Code-Dateien `gemini-web*` / `gemini-mcp*` entfernt ({0} Dateien)"
  },
  "已移除 `{0}` 的自定义值，恢复自适应默认 ({1})": {
    "en": "Removed custom override for `{0}`; restored adaptive default ({1})",
    "ja": "`{0}` のカスタム値を削除し、自動適応の既定値に戻しました ({1})",
    "ko": "`{0}`의 사용자 지정 값을 제거하고 적응형 기본값으로 복원했습니다 ({1})",
    "es": "Valor personalizado de `{0}` eliminado; restaurado valor adaptativo ({1})",
    "fr": "Valeur personnalisée de `{0}` supprimée ; défaut adaptatif rétabli ({1})",
    "de": "Benutzerdefinierter Wert für `{0}` entfernt; adaptiver Standard aktiv ({1})"
  },
  "已绑定本地 {0} ({1}) 自动无感续期：后续遇到 Cookie 轮换过期将后台自动重连。": {
    "en": "Bound local {0} ({1}) for seamless auto-renewal: rotated/expired cookies will reconnect automatically in the background.",
    "ja": "ローカル {0} ({1}) の自動セッション更新を紐付けました（Cookie 期限切れ時はバックグラウンドで自動再接続します）。",
    "ko": "로컬 {0} ({1}) 자동 무감지 갱신 바인딩 완료: 이후 Cookie 만료 시 백그라운드에서 자동 재연결됩니다.",
    "es": "Vinculado {0} local ({1}) para autorrenovación: las cookies caducadas se reconectarán en segundo plano.",
    "fr": "{0} local ({1}) lié pour renouvellement auto : reconnexion transparente si les cookies expirent.",
    "de": "Lokales {0} ({1}) für Auto-Erneuerung gebunden: abgelaufene Cookies werden im Hintergrund erneuert."
  },
  "已自动连接本地 {0} ({1}) 并开启过期自动无感续期。": {
    "en": "Auto-connected local {0} ({1}) and enabled seamless session auto-renewal.",
    "ja": "ローカル {0} ({1}) に自動接続し、期限切れ時の自動更新を有効化しました。",
    "ko": "로컬 {0} ({1}) 자동 연결 및 만료 시 무감지 자동 갱신을 활성화했습니다.",
    "es": "Conectado automáticamente a {0} local ({1}) con autorrenovación activada.",
    "fr": "Connecté automatiquement à {0} local ({1}) avec renouvellement auto activé.",
    "de": "Automatisch mit lokalem {0} ({1}) verbunden und Auto-Erneuerung aktiviert."
  },
  "已规范化并保存 {0} 个 Cookie 到 {1} (权限 0600)": {
    "en": "Normalized and saved {0} cookies to {1} (mode 0600)",
    "ja": "{0} 個の Cookie を正規化して {1} に保存しました (権限 0600)",
    "ko": "{0}개 Cookie를 정규화하여 {1}에 저장했습니다 (권한 0600)",
    "es": "Normalizadas y guardadas {0} cookies en {1} (permisos 0600)",
    "fr": "{0} cookies normalisés et enregistrés dans {1} (permissions 0600)",
    "de": "{0} Cookies normalisiert und in {1} gespeichert (Modus 0600)"
  },
  "已解析键值数量: {0}": {
    "en": "Parsed key-value count: {0}",
    "ja": "解析済みキー数: {0}",
    "ko": "파싱된 키-값 개수: {0}",
    "es": "Cantidad de claves analizadas: {0}",
    "fr": "Nombre de clés analysées : {0}",
    "de": "Anzahl gelesener Schlüssel: {0}"
  },
  "已记录答案，请继续回答问题 {0}": {
    "en": "Answer recorded; continue to Question {0}",
    "ja": "回答を記録しました。設問 {0} に進んでください",
    "ko": "답변 기록됨; 다음 문항 {0}에 답해 주세요",
    "es": "Respuesta guardada; continúa con la pregunta {0}",
    "fr": "Réponse enregistrée ; passez à la question {0}",
    "de": "Antwort gespeichert; weiter mit Frage {0}"
  },
  "已记录自定义答案，请继续回答问题 {0}": {
    "en": "Custom answer recorded; continue to Question {0}",
    "ja": "自由回答を記録しました。設問 {0} に進んでください",
    "ko": "직접 답변 기록됨; 다음 문항 {0}에 답해 주세요",
    "es": "Respuesta personalizada guardada; continúa con la pregunta {0}",
    "fr": "Réponse libre enregistrée ; passez à la question {0}",
    "de": "Eigene Antwort gespeichert; weiter mit Frage {0}"
  },
  "已轮换 256-bit 主密钥、HMAC 签发种子{0}（所有历史子令牌均已立即作废）。": {
    "en": "Rotated 256-bit master key, HMAC signing seed{0} (all previously issued child tokens are immediately invalidated).",
    "ja": "256-bit マスターキーと HMAC 署名シード{0}をローテーションしました（過去のサブトークンはすべて即時失効）。",
    "ko": "256비트 마스터 키 및 HMAC 서명 시드{0} 교체 완료 (이전 하위 토큰 모두 즉시 무효화됨).",
    "es": "Rotada clave maestra de 256 bits y semilla HMAC{0} (todos los subtokens anteriores quedan anulados).",
    "fr": "Clé maître 256 bits et graine HMAC{0} renouvelées (tous les anciens sous-jetons sont invalidés).",
    "de": "256-Bit-Master-Key und HMAC-Seed{0} rotiert (alle bisherigen Sub-Tokens sofort ungültig)."
  },
  "已轮换主 Vertex API Key ({0})": {
    "en": "Rotated primary Vertex API key ({0})",
    "ja": "メイン Vertex API キーをローテーションしました ({0})",
    "ko": "기본 Vertex API Key 교체됨 ({0})",
    "es": "Clave API Vertex principal rotada ({0})",
    "fr": "Clé API Vertex principale renouvelée ({0})",
    "de": "Primärer Vertex-API-Key rotiert ({0})"
  },
  "已轮换主 Vertex API Key ({0}):": {
    "en": "Rotated primary Vertex API key ({0}):",
    "ja": "メイン Vertex API キーをローテーションしました ({0}):",
    "ko": "기본 Vertex API Key 교체됨 ({0}):",
    "es": "Clave API Vertex principal rotada ({0}):",
    "fr": "Clé API Vertex principale renouvelée ({0}) :",
    "de": "Primärer Vertex-API-Key rotiert ({0}):"
  },
  "已追加 {0} 条更早的网页历史会话": {
    "en": "Appended {0} earlier Gemini Web conversations",
    "ja": "さらに古い Web 履歴セッションを {0} 件追加しました",
    "ko": "이전 웹 대화 기록 {0}개 추가됨",
    "es": "Añadidas {0} sesiones web anteriores",
    "fr": "{0} sessions web plus anciennes ajoutées",
    "de": "{0} ältere Web-Sitzungen nachgeladen"
  },
  "已选: {0}": {
    "en": "Selected: {0}",
    "ja": "選択済: {0}",
    "ko": "선택됨: {0}",
    "es": "Seleccionado: {0}",
    "fr": "Sélectionné : {0}",
    "de": "Ausgewählt: {0}"
  },
  "开启: {0}": {
    "en": "Enable:  {0}",
    "ja": "有効化: {0}",
    "ko": "활성화: {0}",
    "es": "Activar: {0}",
    "fr": "Activer : {0}",
    "de": "Aktivieren: {0}"
  },
  "当前 Agent 子模式: {0} {1}": {
    "en": "Current Agent sub-mode: {0} {1}",
    "ja": "現在の Agent サブモード: {0} {1}",
    "ko": "현재 Agent 하위 모드: {0} {1}",
    "es": "Submodo de Agent actual: {0} {1}",
    "fr": "Sous-mode Agent actuel : {0} {1}",
    "de": "Aktueller Agent-Untermodus: {0} {1}"
  },
  "当前 Google 账号下暂无网页历史会话 (HTTP {0})": {
    "en": "No Gemini Web conversations found on this Google account (HTTP {0})",
    "ja": "この Google アカウントには Web 履歴セッションがありません (HTTP {0})",
    "ko": "현재 Google 계정에 웹 대화 기록이 없습니다 (HTTP {0})",
    "es": "No hay historial de conversaciones web en esta cuenta Google (HTTP {0})",
    "fr": "Aucune conversation web trouvée sur ce compte Google (HTTP {0})",
    "de": "Keine Web-Konversationen in diesem Google-Konto gefunden (HTTP {0})"
  },
  "当前 effort: {0}  {1}": {
    "en": "Current effort: {0}  {1}",
    "ja": "現在の effort: {0}  {1}",
    "ko": "현재 effort: {0}  {1}",
    "es": "Effort actual: {0}  {1}",
    "fr": "Effort actuel : {0}  {1}",
    "de": "Aktueller Effort: {0}  {1}"
  },
  "当前: {0}（可选: auto / remy / janus / vesper / chat）": {
    "en": "Current: {0} (options: auto / remy / janus / vesper / chat)",
    "ja": "現在: {0}（選択可: auto / remy / janus / vesper / chat）",
    "ko": "현재: {0} (선택 가능: auto / remy / janus / vesper / chat)",
    "es": "Actual: {0} (opciones: auto / remy / janus / vesper / chat)",
    "fr": "Actuel : {0} (options : auto / remy / janus / vesper / chat)",
    "de": "Aktuell: {0} (Optionen: auto / remy / janus / vesper / chat)"
  },
  "当前会话上一轮任务 ({0}) 仍在云端运行中；请调用 agx_task_status(task_id='{1}', wait_seconds=25) 等待结果，或调用 agx_task_cancel 终止后再发新消息。": {
    "en": "Previous turn task ({0}) for this session is still running in the cloud; poll `agx_task_status(task_id='{1}', wait_seconds=25)` or cancel via `agx_task_cancel` before sending a new message.",
    "ja": "このセッションの前タスク ({0}) がクラウドで実行中です。`agx_task_status(task_id='{1}', wait_seconds=25)` で完了を待つか、`agx_task_cancel` で停止してから送信してください。",
    "ko": "이 세션의 이전 작업({0})이 아직 클라우드에서 실행 중입니다. `agx_task_status(task_id='{1}', wait_seconds=25)`로 대기하거나 `agx_task_cancel`로 종료한 뒤 새 메시지를 보내세요.",
    "es": "La tarea anterior ({0}) sigue activa en la nube; consulta `agx_task_status(task_id='{1}', wait_seconds=25)` o cancélala con `agx_task_cancel`.",
    "fr": "La tâche précédente ({0}) est encore en cours ; appelez `agx_task_status(task_id='{1}', wait_seconds=25)` ou `agx_task_cancel`.",
    "de": "Vorherige Aufgabe ({0}) läuft noch in der Cloud; mit `agx_task_status(task_id='{1}', wait_seconds=25)` warten oder per `agx_task_cancel` abbrechen."
  },
  "当前会话挂起在交互卡片状态 ({0}, task_id='{1}')；请先向用户展示卡片并调用 agx_task_reply(task_id='{2}', ...) 提交回复。": {
    "en": "Session is paused on an interactive card ({0}, `task_id='{1}'`); show the card to the user and submit their response via `agx_task_reply(task_id='{2}', ...)`.",
    "ja": "セッションは対話カード待ち状態です ({0}, `task_id='{1}'`)。ユーザーにカードを提示し、`agx_task_reply(task_id='{2}', ...)` で回答を送信してください。",
    "ko": "현재 세션이 대화형 카드 상태({0}, `task_id='{1}'`)에서 대기 중입니다. 사용자에게 카드를 보여주고 `agx_task_reply(task_id='{2}', ...)`로 응답을 제출하세요.",
    "es": "La sesión espera respuesta en una tarjeta interactiva ({0}, `task_id='{1}'`); muéstrala al usuario y llama a `agx_task_reply(task_id='{2}', ...)`.",
    "fr": "Session en attente sur une carte interactive ({0}, `task_id='{1}'`) ; présentez-la à l'utilisateur puis appelez `agx_task_reply(task_id='{2}', ...)`.",
    "de": "Sitzung wartet auf eine interaktive Karte ({0}, `task_id='{1}'`); dem Nutzer zeigen und per `agx_task_reply(task_id='{2}', ...)` antworten."
  },
  "当前剪贴板已包含 Google 登录态 Cookie（共 {0} 个键），正在保存并同步配置...": {
    "en": "Clipboard already contains authenticated Google cookies ({0} keys); saving and syncing...",
    "ja": "現在のクリップボードに Google ログイン Cookie（計 {0} キー）が見つかりました。保存・同期中...",
    "ko": "현재 클립보드에 Google 로그인 Cookie(총 {0}개 키)가 포함되어 있어 저장 및 동기화 중입니다...",
    "es": "El portapapeles ya contiene cookies de sesión de Google ({0} claves); guardando y sincronizando...",
    "fr": "Le presse-papiers contient déjà des cookies Google ({0} clés) ; sauvegarde et synchronisation...",
    "de": "Zwischenablage enthält bereits Google-Login-Cookies ({0} Schlüssel); wird gespeichert und synchronisiert..."
  },
  "当前模型: {0}": {
    "en": "Current model: {0}",
    "ja": "現在のモデル: {0}",
    "ko": "현재 모델: {0}",
    "es": "Modelo actual: {0}",
    "fr": "Modèle actuel : {0}",
    "de": "Aktuelles Modell: {0}"
  },
  "当前模型: {0}   effort: {1}   thinking: {2}": {
    "en": "Model: {0}   effort: {1}   thinking: {2}",
    "ja": "モデル: {0}   effort: {1}   thinking: {2}",
    "ko": "현재 모델: {0}   effort: {1}   thinking: {2}",
    "es": "Modelo: {0}   effort: {1}   thinking: {2}",
    "fr": "Modèle : {0}   effort : {1}   thinking : {2}",
    "de": "Modell: {0}   effort: {1}   thinking: {2}"
  },
  "当前模型: {0} (effort={1})": {
    "en": "Current model: {0} (effort={1})",
    "ja": "現在のモデル: {0} (effort={1})",
    "ko": "현재 모델: {0} (effort={1})",
    "es": "Modelo actual: {0} (effort={1})",
    "fr": "Modèle actuel : {0} (effort={1})",
    "de": "Aktuelles Modell: {0} (effort={1})"
  },
  "当前生效语言: {0} ({1}) | 来源={2} | 配置项 ui.lang={3}": {
    "en": "Active language: {0} ({1}) | source={2} | config ui.lang={3}",
    "ja": "有効な言語: {0} ({1}) | 決定元={2} | 設定 ui.lang={3}",
    "ko": "현재 적용 언어: {0} ({1}) | 출처={2} | 설정 ui.lang={3}",
    "es": "Idioma activo: {0} ({1}) | origen={2} | config ui.lang={3}",
    "fr": "Langue active : {0} ({1}) | source={2} | config ui.lang={3}",
    "de": "Aktive Sprache: {0} ({1}) | Quelle={2} | Konfig ui.lang={3}"
  },
  "当前空闲超时: {0}s（持续收到思考或正文帧期间自动续期；可用 `/timeout 1200` 热修改）": {
    "en": "Current idle timeout: {0}s (auto-renews while receiving thought/text frames; update live with `/timeout 1200`)",
    "ja": "現在の無通信タイムアウト: {0}s（思考・本文受信中は自動延長。`/timeout 1200` で即時変更可）",
    "ko": "현재 유휴 타임아웃: {0}s (사고/본문 프레임 수신 중 자동 연장; `/timeout 1200`으로 즉시 변경 가능)",
    "es": "Tiempo de inactividad actual: {0}s (autorrenovable al recibir datos; cambia con `/timeout 1200`)",
    "fr": "Délai d'inactivité actuel : {0}s (renouvelé tant que le flux progresse ; modifiable via `/timeout 1200`)",
    "de": "Aktuelles Idle-Timeout: {0}s (verlängert sich bei aktiven Frames; per `/timeout 1200` änderbar)"
  },
  "当前账号: {0}": {
    "en": "Current account: {0}",
    "ja": "現在のアカウント: {0}",
    "ko": "현재 계정: {0}",
    "es": "Cuenta actual: {0}",
    "fr": "Compte actuel : {0}",
    "de": "Aktuelles Konto: {0}"
  },
  "当前账号下暂无历史会话记录 (HTTP {0})": {
    "en": "No conversation history found on this account (HTTP {0})",
    "ja": "現在のアカウントに会話履歴がありません (HTTP {0})",
    "ko": "현재 계정에 대화 기록이 없습니다 (HTTP {0})",
    "es": "No hay historial de conversaciones en esta cuenta (HTTP {0})",
    "fr": "Aucun historique de conversation sur ce compte (HTTP {0})",
    "de": "Kein Gesprächsverlauf für dieses Konto gefunden (HTTP {0})"
  },
  "当前账号动态生成下拉项: {0}": {
    "en": "Dropdown items dynamically tailored for account: {0}",
    "ja": "現在のアカウント向けに動的生成されたドロップダウン項目: {0}",
    "ko": "현재 계정용 동적 생성 드롭다운 항목: {0}",
    "es": "Elementos desplegables generados para esta cuenta: {0}",
    "fr": "Éléments déroulants générés dynamiquement pour le compte : {0}",
    "de": "Dynamisch für das Konto erzeugte Dropdown-Einträge: {0}"
  },
  "当前账号动态自适应诊断: 最优可用模型={0} (effort={1}) | /agent 沙盒={2} | 实时模型数={3}": {
    "en": "Adaptive account diagnostics: best model={0} (effort={1}) | /agent sandbox={2} | live models={3}",
    "ja": "アカウント自動適応診断: 最優モデル={0} (effort={1}) | /agent サンドボックス={2} | モデル数={3}",
    "ko": "현재 계정 적응형 진단: 최적 모델={0} (effort={1}) | /agent 샌드박스={2} | 실시간 모델 수={3}",
    "es": "Diagnóstico adaptativo: mejor modelo={0} (effort={1}) | sandbox /agent={2} | modelos en vivo={3}",
    "fr": "Diagnostic adaptatif : meilleur modèle={0} (effort={1}) | sandbox /agent={2} | modèles={3}",
    "de": "Adaptive Kontodiagnose: bestes Modell={0} (effort={1}) | /agent-Sandbox={2} | Live-Modelle={3}"
  },
  "当前账号可选模型:    {0}": {
    "en": "Account models:        {0}",
    "ja": "利用可能モデル:        {0}",
    "ko": "계정 선택 가능 모델:   {0}",
    "es": "Modelos disponibles:   {0}",
    "fr": "Modèles disponibles :  {0}",
    "de": "Verfügbare Modelle:    {0}"
  },
  "当前账号可选模型:   {0}": {
    "en": "Account models:         {0}",
    "ja": "利用可能モデル:         {0}",
    "ko": "계정 선택 가능 모델:    {0}",
    "es": "Modelos disponibles:    {0}",
    "fr": "Modèles disponibles :   {0}",
    "de": "Verfügbare Modelle:     {0}"
  },
  "当前账号实时可用模型 (otAQ7b, 共 {0} 个)": {
    "en": "Live Available Models on Account (otAQ7b, {0} total)",
    "ja": "アカウントのリアルタイム利用可能モデル (otAQ7b, 計 {0} 個)",
    "ko": "현재 계정 실시간 사용 가능 모델 (otAQ7b, 총 {0}개)",
    "es": "Modelos disponibles en vivo en la cuenta (otAQ7b, {0} en total)",
    "fr": "Modèles disponibles en direct sur le compte (otAQ7b, {0} au total)",
    "de": "Verfügbare Live-Modelle des Kontos (otAQ7b, {0} gesamt)"
  },
  "当前账号模型: {0}": {
    "en": "Account models: {0}",
    "ja": "アカウントモデル: {0}",
    "ko": "계정 모델: {0}",
    "es": "Modelos de la cuenta: {0}",
    "fr": "Modèles du compte : {0}",
    "de": "Kontomodelle: {0}"
  },
  "当前输入内容是 {0}（不是 Cookie）。这通常是因为刚复制了终端命令覆盖了剪贴板；若处于监听模式，请保持终端不要关，切回浏览器重新右键点 Copy -> Copy as cURL。": {
    "en": "Input looks like {0} (not cookies). Usually this happens when copying a terminal command overwrote your clipboard; keep this terminal open, switch back to the browser, and choose `Copy -> Copy as cURL`.",
    "ja": "入力内容は {0} です（Cookie ではありません）。ターミナルコマンドのコピーで上書きされた可能性があります。このままブラウザに戻り `Copy -> Copy as cURL` を実行してください。",
    "ko": "현재 입력 내용은 {0}입니다(Cookie 아님). 터미널 명령 복사로 클립보드가 덮어써졌을 수 있으니 터미널을 닫지 말고 브라우저에서 다시 `Copy -> Copy as cURL`을 선택하세요.",
    "es": "La entrada parece {0} (no cookies). Mantén esta terminal abierta, vuelve al navegador y elige `Copy -> Copy as cURL`.",
    "fr": "L'entrée ressemble à {0} (pas des cookies). Gardez ce terminal ouvert, retournez au navigateur et cliquez sur `Copy -> Copy as cURL`.",
    "de": "Eingabe sieht nach {0} aus (keine Cookies). Lassen Sie das Terminal offen und wählen Sie im Browser erneut `Copy -> Copy as cURL`."
  },
  "思考 {0}s": {
    "en": "Thought {0}s",
    "ja": "思考 {0}s",
    "ko": "사고 {0}s",
    "es": "Pensó {0}s",
    "fr": "Réflexion {0}s",
    "de": "Gedacht {0}s"
  },
  "思考中 ({0}s)... Esc/Ctrl+C 中断": {
    "en": "Thinking ({0}s)... Esc/Ctrl+C interrupt",
    "ja": "思考中 ({0}s)... Esc/Ctrl+C で中断",
    "ko": "사고 중 ({0}s)... Esc/Ctrl+C 중단",
    "es": "Pensando ({0}s)... Esc/Ctrl+C interrumpir",
    "fr": "Réflexion ({0}s)... Échap/Ctrl+C interrompre",
    "de": "Denkt nach ({0}s)... Esc/Ctrl+C abbrechen"
  },
  "思考中 ({0}s)... 按 Esc 或 Ctrl+C 中断 (活跃思考自动续期 · 空闲上限 {1}s)": {
    "en": "Thinking ({0}s)... Esc/Ctrl+C to interrupt (auto-renews while active · idle limit {1}s)",
    "ja": "思考中 ({0}s)... Esc または Ctrl+C で中断 (アクティブ思考中は自動延長 · 無通信上限 {1}s)",
    "ko": "사고 중 ({0}s)... Esc 또는 Ctrl+C로 중단 (활성 사고 중 자동 연장 · 유휴 상한 {1}s)",
    "es": "Pensando ({0}s)... Esc o Ctrl+C para interrumpir (autorrenovable · límite inactivo {1}s)",
    "fr": "Réflexion ({0}s)... Échap ou Ctrl+C pour interrompre (renouvellement auto · inactivité max {1}s)",
    "de": "Denkt nach ({0}s)... Esc oder Ctrl+C zum Abbrechen (Auto-Verlängerung · Idle-Limit {1}s)"
  },
  "手动环境变量:      ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude": {
    "en": "Manual env vars:        ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude",
    "ja": "手動環境変数起動:      ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude",
    "ko": "수동 환경 변수 실행:    ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude",
    "es": "Variables manuales:         ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude",
    "fr": "Variables manuelles :   ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude",
    "de": "Manuelle Umgebungsvars: ANTHROPIC_BASE_URL={0} ANTHROPIC_AUTH_TOKEN={1} claude"
  },
  "手动环境变量:      GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'": {
    "en": "Manual env vars:        GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'",
    "ja": "手動環境変数起動:      GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'",
    "ko": "수동 환경 변수 실행:    GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'",
    "es": "Variables manuales:         GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'",
    "fr": "Variables manuelles :   GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'",
    "de": "Manuelle Umgebungsvars: GOOGLE_GEMINI_BASE_URL={0} GEMINI_API_KEY={1} agy --settings '{\"modelProvider\":\"gemini\"}'"
  },
  "执行出错: {0}": {
    "en": "Execution error: {0}",
    "ja": "実行エラー: {0}",
    "ko": "실행 오류: {0}",
    "es": "Error de ejecución: {0}",
    "fr": "Erreur d'exécution : {0}",
    "de": "Ausführungsfehler: {0}"
  },
  "扫描本地浏览器 Cookie 失败: {0}": {
    "en": "Failed to scan local browser cookies: {0}",
    "ja": "ローカルブラウザ Cookie のスキャンに失敗: {0}",
    "ko": "로컬 브라우저 Cookie 스캔 실패: {0}",
    "es": "Error al escanear cookies del navegador local: {0}",
    "fr": "Échec du scan des cookies navigateur : {0}",
    "de": "Lokaler Browser-Cookie-Scan fehlgeschlagen: {0}"
  },
  "拉取会话列表失败: {0}": {
    "en": "Failed to fetch conversation list: {0}",
    "ja": "セッション一覧の取得に失敗: {0}",
    "ko": "세션 목록 가져오기 실패: {0}",
    "es": "Error al obtener lista de sesiones: {0}",
    "fr": "Échec de récupération des sessions : {0}",
    "de": "Sitzungsliste konnte nicht geladen werden: {0}"
  },
  "拉取历史会话失败: {0}": {
    "en": "Failed to fetch conversation history: {0}",
    "ja": "履歴セッションの取得に失敗: {0}",
    "ko": "대화 기록 가져오기 실패: {0}",
    "es": "Error al obtener historial: {0}",
    "fr": "Échec de récupération de l'historique : {0}",
    "de": "Verlauf konnte nicht geladen werden: {0}"
  },
  "拒绝写入非常规文件或符号链接: {0}": {
    "en": "Refused to write to non-regular file or symlink: {0}",
    "ja": "通常ファイル以外またはシンボリックリンクへの書き込みを拒否しました: {0}",
    "ko": "비정규 파일 또는 심볼릭 링크에 대한 쓰기가 거부되었습니다: {0}",
    "es": "Se rechazó escribir en un archivo no regular o enlace simbólico: {0}",
    "fr": "Écriture refusée vers un fichier non régulier ou lien symbolique : {0}",
    "de": "Schreiben in Nicht-Regulärdatei oder Symlink verweigert: {0}"
  },
  "控制面 (batchexecute MaZiqc): {0}": {
    "en": "Control plane (batchexecute MaZiqc): {0}",
    "ja": "制御プレーン (batchexecute MaZiqc): {0}",
    "ko": "제어 플레인 (batchexecute MaZiqc): {0}",
    "es": "Plano de control (batchexecute MaZiqc): {0}",
    "fr": "Plan de contrôle (batchexecute MaZiqc) : {0}",
    "de": "Control-Plane (batchexecute MaZiqc): {0}"
  },
  "推荐后续方向 · {0}": {
    "en": "Suggested Next Steps · {0}",
    "ja": "次の候補アクション · {0}",
    "ko": "추천 후속 방향 · {0}",
    "es": "Siguientes pasos · {0}",
    "fr": "Pistes suggérées · {0}",
    "de": "Nächste Schritte · {0}"
  },
  "提示: 端口 {0} 已被其它进程占用，网关已自动切换并保存可用端口 {1}。": {
    "en": "Notice: Port {0} is already in use; gateway automatically switched to and saved free port {1}.",
    "ja": "案内: ポート {0} が使用中のため、空きポート {1} に自動切替して保存しました。",
    "ko": "안내: 포트 {0}이(가) 사용 중이어서 빈 포트 {1}(으)로 자동 전환 및 저장했습니다.",
    "es": "Aviso: El puerto {0} está ocupado; la pasarela cambió automáticamente al puerto {1}.",
    "fr": "Info : Le port {0} est occupé ; basculement automatique sur le port libre {1}.",
    "de": "Hinweis: Port {0} ist belegt; Gateway automatisch auf freien Port {1} umgestellt."
  },
  "插件严格校验未通过: {0}": {
    "en": "Plugin validation failed: {0}"
  },
  "操作确认 · {0}": {
    "en": "Action Confirmation · {0}",
    "ja": "操作の確認 · {0}",
    "ko": "작업 확인 · {0}",
    "es": "Confirmación · {0}",
    "fr": "Confirmation · {0}",
    "de": "Bestätigung · {0}"
  },
  "操作确认卡片 · {0}": {
    "en": "Action Confirmation Card · {0}",
    "ja": "操作確認カード · {0}",
    "ko": "작업 확인 카드 · {0}",
    "es": "Tarjeta de confirmación · {0}",
    "fr": "Carte de confirmation · {0}",
    "de": "Bestätigungskarte · {0}"
  },
  "操作确认卡片: {0}": {
    "en": "Action confirmation card: {0}",
    "ja": "操作確認カード: {0}",
    "ko": "작업 확인 카드: {0}",
    "es": "Tarjeta de confirmación: {0}",
    "fr": "Carte de confirmation : {0}",
    "de": "Bestätigungskarte: {0}"
  },
  "方案 A (BG3 HTTP executeSubscription): {0}": {
    "en": "Channel A (BG3 HTTP executeSubscription): {0}",
    "ja": "チャネル A (BG3 HTTP executeSubscription): {0}",
    "ko": "채널 A (BG3 HTTP executeSubscription): {0}",
    "es": "Canal A (BG3 HTTP executeSubscription): {0}",
    "fr": "Canal A (BG3 HTTP executeSubscription) : {0}",
    "de": "Kanal A (BG3 HTTP executeSubscription): {0}"
  },
  "方案 B (BG3 WebChannel /v1/executeGraphqlStream): {0}": {
    "en": "Channel B (BG3 WebChannel /v1/executeGraphqlStream): {0}",
    "ja": "チャネル B (BG3 WebChannel /v1/executeGraphqlStream): {0}",
    "ko": "채널 B (BG3 WebChannel /v1/executeGraphqlStream): {0}",
    "es": "Canal B (BG3 WebChannel /v1/executeGraphqlStream): {0}",
    "fr": "Canal B (BG3 WebChannel /v1/executeGraphqlStream) : {0}",
    "de": "Kanal B (BG3 WebChannel /v1/executeGraphqlStream): {0}"
  },
  "无效的 TTL 格式: {0}（示例: 15m, 2h, 1d, 600s）": {
    "en": "Invalid TTL format: {0} (examples: 15m, 2h, 1d, 600s)",
    "ja": "無効な TTL 形式: {0}（例: 15m, 2h, 1d, 600s）",
    "ko": "잘못된 TTL 형식: {0} (예: 15m, 2h, 1d, 600s)",
    "es": "Formato TTL inválido: {0} (ejemplos: 15m, 2h, 1d, 600s)",
    "fr": "Format TTL invalide : {0} (exemples : 15m, 2h, 1d, 600s)",
    "de": "Ungültiges TTL-Format: {0} (Beispiele: 15m, 2h, 1d, 600s)"
  },
  "无效端口号 '{0}'，必须为 1-65535（前台临时随机端口可传 0）": {
    "en": "Invalid port '{0}'; must be 1-65535 (or 0 for ephemeral foreground port)"
  },
  "无效端口号 '{0}'，支持 1-65535 或 0（系统随机分配）。": {
    "en": "Invalid port '{0}'; valid range is 1-65535 or 0 (OS-assigned)."
  },
  "无效端口号 '{0}'：init 必须指定 1-65535 范围内的固定端口。": {
    "en": "Invalid port '{0}': `init` requires a fixed port in 1-65535."
  },
  "无效端口号: {0}": {
    "en": "Invalid port: {0}",
    "ja": "無効なポート番号: {0}",
    "ko": "잘못된 포트 번호: {0}",
    "es": "Puerto inválido: {0}",
    "fr": "Port invalide : {0}",
    "de": "Ungültiger Port: {0}"
  },
  "无效端口号: {0}（范围 0-65535）": {
    "en": "Invalid port: {0} (range 0-65535)",
    "ja": "無効なポート番号: {0}（範囲 0-65535）",
    "ko": "잘못된 포트 번호: {0} (범위 0-65535)",
    "es": "Puerto inválido: {0} (rango 0-65535)",
    "fr": "Port invalide : {0} (plage 0-65535)",
    "de": "Ungültiger Port: {0} (Bereich 0-65535)"
  },
  "无效端口号: {0}，示例: /gw start 18080": {
    "en": "Invalid port: {0}, e.g. `/gw start 18080`",
    "ja": "無効なポート番号: {0}（例: `/gw start 18080`）",
    "ko": "잘못된 포트 번호: {0}, 예: `/gw start 18080`",
    "es": "Puerto inválido: {0}, ej. `/gw start 18080`",
    "fr": "Port invalide : {0}, ex. `/gw start 18080`",
    "de": "Ungültiger Port: {0}, z. B. `/gw start 18080`"
  },
  "无法将 {0} 解析为布尔值（支持 true/false/1/0/on/off）。": {
    "en": "Cannot parse {0} as boolean (accepted: true/false/1/0/on/off).",
    "ja": "{0} を真偽値として解釈できません（true/false/1/0/on/off に対応）。",
    "ko": "{0}을(를) 불리언으로 파싱할 수 없습니다 (지원: true/false/1/0/on/off).",
    "es": "No se puede interpretar {0} como booleano (usa true/false/1/0/on/off).",
    "fr": "Impossible d'analyser {0} en booléen (accepté : true/false/1/0/on/off).",
    "de": "{0} ist kein gültiger Wahrheitswert (erlaubt: true/false/1/0/on/off)."
  },
  "无法监听 {0}:{1}: {2}": {
    "en": "Failed to bind {0}:{1}: {2}",
    "ja": "{0}:{1} の待受に失敗: {2}",
    "ko": "{0}:{1} 바인딩 실패: {2}",
    "es": "No se pudo escuchar en {0}:{1}: {2}",
    "fr": "Échec d'écoute sur {0}:{1} : {2}",
    "de": "Port {0}:{1} konnte nicht gebunden werden: {2}"
  },
  "无法自动拉起本地网关 ({0})，请先运行 `agx gateway start` 排查端口占用。": {
    "en": "Failed to auto-start local gateway ({0}); run `agx gateway start` directly to check for port conflicts.",
    "ja": "ローカルゲートウェイの自動起動に失敗しました ({0})。`agx gateway start` を実行してポート競合を確認してください。",
    "ko": "로컬 게이트웨이 자동 시작 실패({0}); 먼저 `agx gateway start`를 실행해 포트 충돌을 확인하세요.",
    "es": "No se pudo iniciar la pasarela local ({0}); ejecuta `agx gateway start` para revisar el puerto.",
    "fr": "Impossible de démarrer la passerelle locale ({0}) ; lancez `agx gateway start` pour vérifier le port.",
    "de": "Lokales Gateway konnte nicht gestartet werden ({0}); bitte `agx gateway start` zur Portprüfung ausführen."
  },
  "无法识别会话标识: {0}（支持 c_xxx、16位ID、gemini.google.com/app|agent/... URL 或 share.gemini.google/... 分享链接）": {
    "en": "Unrecognized conversation target: {0} (accepts `c_xxx`, 16-hex ID, `gemini.google.com/app|agent/...` URL, or `share.gemini.google/...` link)",
    "ja": "セッション指定を認識できません: {0}（`c_xxx`・16桁ID・`gemini.google.com/app|agent/...` URL・`share.gemini.google/...` に対応）",
    "ko": "세션 식별자를 인식할 수 없습니다: {0} (`c_xxx`, 16자리 ID, `gemini.google.com/app|agent/...` URL 또는 `share.gemini.google/...` 지원)",
    "es": "Identificador de sesión no reconocido: {0} (admite `c_xxx`, ID hex, URL `gemini.google.com` o `share.gemini.google`)",
    "fr": "Identifiant de session non reconnu : {0} (accepte `c_xxx`, ID hex, URL `gemini.google.com` ou `share.gemini.google`)",
    "de": "Unbekannte Sitzungskennung: {0} (`c_xxx`, 16-Hex-ID, `gemini.google.com`-URL oder `share.gemini.google`-Link erwartet)"
  },
  "日志文件: {0}": {
    "en": "Log file: {0}",
    "ja": "ログファイル: {0}",
    "ko": "로그 파일: {0}",
    "es": "Archivo de registro: {0}",
    "fr": "Fichier journal : {0}",
    "de": "Logdatei: {0}"
  },
  "最近会话: {0}": {
    "en": "Latest session: {0}",
    "ja": "直近セッション: {0}",
    "ko": "최근 세션: {0}",
    "es": "Última sesión: {0}",
    "fr": "Dernière session : {0}",
    "de": "Letzte Sitzung: {0}"
  },
  "最近会话: {0} | {1} | {2}": {
    "en": "Latest session: {0} | {1} | {2}",
    "ja": "直近セッション: {0} | {1} | {2}",
    "ko": "최근 세션: {0} | {1} | {2}",
    "es": "Última sesión: {0} | {1} | {2}",
    "fr": "Dernière session : {0} | {1} | {2}",
    "de": "Letzte Sitzung: {0} | {1} | {2}"
  },
  "未在本机找到 {0} 浏览器的 Cookies 数据库。": {
    "en": "Could not find {0} browser Cookies database on this machine.",
    "ja": "このマシン上で {0} ブラウザの Cookies データベースが見つかりませんでした。",
    "ko": "이 기기에서 {0} 브라우저의 Cookies 데이터베이스를 찾지 못했습니다.",
    "es": "No se encontró la base de datos de Cookies del navegador {0} en este equipo.",
    "fr": "Base de données Cookies du navigateur {0} introuvable sur cette machine.",
    "de": "Cookies-Datenbank des {0}-Browsers auf diesem System nicht gefunden."
  },
  "未在本机找到 {0} 浏览器的 Profile 数据目录。": {
    "en": "Could not find {0} browser profile directory on this machine.",
    "ja": "このマシン上で {0} ブラウザのプロファイルディレクトリが見つかりませんでした。",
    "ko": "이 기기에서 {0} 브라우저의 프로필 디렉터리를 찾지 못했습니다.",
    "es": "No se encontró el directorio de perfiles del navegador {0} en este equipo.",
    "fr": "Dossier de profils du navigateur {0} introuvable sur cette machine.",
    "de": "Profilverzeichnis des {0}-Browsers auf diesem System nicht gefunden."
  },
  "未找到任务: {0}": {
    "en": "Task not found: {0}",
    "ja": "タスクが見つかりません: {0}",
    "ko": "작업을 찾을 수 없음: {0}",
    "es": "Tarea no encontrada: {0}",
    "fr": "Tâche introuvable : {0}",
    "de": "Aufgabe nicht gefunden: {0}"
  },
  "未找到匹配的 API Key: {0}": {
    "en": "No matching API key found: {0}",
    "ja": "一致する API キーが見つかりません: {0}",
    "ko": "일치하는 API Key를 찾을 수 없음: {0}",
    "es": "No se encontró ninguna clave API coincidente: {0}",
    "fr": "Aucune clé API correspondante : {0}",
    "de": "Kein passender API-Key gefunden: {0}"
  },
  "未找到匹配的浏览器 Profile: {0}": {
    "en": "No matching browser profile found: {0}",
    "ja": "一致するブラウザプロファイルが見つかりません: {0}",
    "ko": "일치하는 브라우저 프로필을 찾을 수 없음: {0}",
    "es": "No se encontró ningún perfil coincidente: {0}",
    "fr": "Aucun profil navigateur correspondant : {0}",
    "de": "Kein passendes Browser-Profil gefunden: {0}"
  },
  "未找到指定的 Cookie 文件: {0}": {
    "en": "Specified cookie file not found: {0}",
    "ja": "指定された Cookie ファイルが見つかりません: {0}",
    "ko": "지정한 Cookie 파일을 찾을 수 없음: {0}",
    "es": "Archivo Cookie especificado no encontrado: {0}",
    "fr": "Fichier Cookie spécifié introuvable : {0}",
    "de": "Angegebene Cookie-Datei nicht gefunden: {0}"
  },
  "未捕获到事件载荷，原始下行片段: {0}": {
    "en": "No event payload captured; raw downstream snippet: {0}"
  },
  "未知工具: {0}": {
    "en": "Unknown tool: {0}"
  },
  "未知斜杠命令 '{0}'": {
    "en": "Unknown Slash Command '{0}'",
    "ja": "不明なスラッシュコマンド '{0}'",
    "ko": "알 수 없는 슬래시 명령 '{0}'",
    "es": "Comando desconocido '{0}'",
    "fr": "Commande inconnue '{0}'",
    "de": "Unbekannter Slash-Befehl '{0}'"
  },
  "未知斜杠命令 '{0}'，输入 /help 查看全部命令；如需按普通文本发送请用 //{1}": {
    "en": "Unknown slash command '{0}'; type `/help` for commands, or prefix `//{1}` to send as text",
    "ja": "不明なコマンド '{0}' です。`/help` で一覧表示、通常文として送る場合は `//{1}` を入力してください",
    "ko": "알 수 없는 명령 '{0}'입니다. `/help`로 명령을 확인하거나 일반 텍스트로 보내려면 `//{1}`을 사용하세요",
    "es": "Comando desconocido '{0}'; escribe `/help` o usa `//{1}` para enviarlo como texto",
    "fr": "Commande inconnue '{0}' ; tapez `/help` ou `//{1}` pour envoyer du texte",
    "de": "Unbekannter Befehl '{0}'; `/help` für Hilfe oder `//{1}` für normalen Text"
  },
  "未知的 effort 档位 '{0}'。支持: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) 或 THINKING_LEVEL_*。": {
    "en": "Unknown effort level '{0}'. Supported: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) or THINKING_LEVEL_*.",
    "ja": "不明な effort 指定 '{0}' です。対応値: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) または THINKING_LEVEL_*。",
    "ko": "알 수 없는 effort 단계 '{0}'입니다. 지원: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) 또는 THINKING_LEVEL_*.",
    "es": "Nivel de effort desconocido '{0}'. Admitidos: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) o THINKING_LEVEL_*.",
    "fr": "Niveau d'effort inconnu '{0}'. Valeurs : auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) ou THINKING_LEVEL_*.",
    "de": "Unbekannte Effort-Stufe '{0}'. Unterstützt: auto / low(standard) / medium / high(extended) / max(xhigh, deep-think) oder THINKING_LEVEL_*."
  },
  "未知的模型标识 '{0}'。支持类别别名: {1}；当前账号实时模型: {2}；或传入 16 位十六进制 modeId（可用 `agx models` 查看详情）。": {
    "en": "Unknown model identifier '{0}'. Supported tier aliases: {1}; account live models: {2}; or pass a 16-hex `modeId` (run `agx models` for details).",
    "ja": "不明なモデル指定 '{0}' です。対応エイリアス: {1}；アカウントの実モデル: {2}；または16桁 `modeId` を指定してください（詳細は `agx models`）。",
    "ko": "알 수 없는 모델 식별자 '{0}'입니다. 지원 별칭: {1}; 계정 실시간 모델: {2}; 또는 16자리 `modeId`를 전달하세요 (`agx models` 참고).",
    "es": "Modelo desconocido '{0}'. Alias admitidos: {1}; modelos de la cuenta: {2}; o `modeId` de 16 hex (ver `agx models`).",
    "fr": "Modèle inconnu '{0}'. Alias : {1} ; modèles du compte : {2} ; ou `modeId` 16 hex (voir `agx models`).",
    "de": "Unbekanntes Modell '{0}'. Unterstützte Aliase: {1}; Kontomodelle: {2}; oder 16-Hex-`modeId` (`agx models` für Details)."
  },
  "未知的模型标识 '{0}'。支持类别别名: {1}；或传入 16 位十六进制 modeId（可用 `agx models` 查看详情）。": {
    "en": "Unknown model identifier '{0}'. Supported tier aliases: {1}; or pass a 16-hex `modeId` (run `agx models` for details).",
    "ja": "不明なモデル指定 '{0}' です。対応エイリアス: {1}；または16桁 `modeId` を指定してください（詳細は `agx models`）。",
    "ko": "알 수 없는 모델 식별자 '{0}'입니다. 지원 별칭: {1}; 또는 16자리 `modeId`를 전달하세요 (`agx models` 참고).",
    "es": "Modelo desconocido '{0}'. Alias admitidos: {1}; o `modeId` de 16 hex (ver `agx models`).",
    "fr": "Modèle inconnu '{0}'. Alias : {1} ; ou `modeId` 16 hex (voir `agx models`).",
    "de": "Unbekanntes Modell '{0}'. Unterstützte Aliase: {1}; oder 16-Hex-`modeId` (`agx models` für Details)."
  },
  "未知的模型标识 '{0}'。支持类别别名: {1}{2}；或传入 16 位十六进制 modeId（可用 `agx models` 查看详情）。": {
    "en": "Unknown model identifier '{0}'. Supported tier aliases: {1}{2}; or pass a 16-hex `modeId` (run `agx models` for details).",
    "ja": "不明なモデル指定 '{0}' です。対応エイリアス: {1}{2}；または16桁 `modeId` を指定してください（詳細は `agx models`）。",
    "ko": "알 수 없는 모델 식별자 '{0}'입니다. 지원 별칭: {1}{2}; 또는 16자리 `modeId`를 전달하세요 (`agx models` 참고).",
    "es": "Modelo desconocido '{0}'. Alias admitidos: {1}{2}; o `modeId` de 16 hex (ver `agx models`).",
    "fr": "Modèle inconnu '{0}'. Alias : {1}{2} ; ou `modeId` 16 hex (voir `agx models`).",
    "de": "Unbekanntes Modell '{0}'. Unterstützte Aliase: {1}{2}; oder 16-Hex-`modeId` (`agx models` für Details)."
  },
  "未知的配置键 `{0}`。支持的键包括: {1}": {
    "en": "Unknown configuration key `{0}`. Supported keys: {1}",
    "ja": "不明な設定キー `{0}` です。利用可能なキー: {1}",
    "ko": "알 수 없는 설정 키 `{0}`입니다. 지원되는 키: {1}",
    "es": "Clave de configuración desconocida `{0}`. Claves admitidas: {1}",
    "fr": "Clé de configuration inconnue `{0}`. Clés prises en charge : {1}",
    "de": "Unbekannter Konfigurationsschlüssel `{0}`. Unterstützte Schlüssel: {1}"
  },
  "未能从 macOS 钥匙串读取 `{0}` ({1})。若拒绝了钥匙串弹窗，可重新运行并在系统弹窗中点击“始终允许”，或改用 `agx login --clipboard` 复制 cURL。": {
    "en": "Could not read `{0}` from macOS Keychain ({1}). If you dismissed the Keychain prompt, re-run and click 'Always Allow', or use `agx login --clipboard` with Copy as cURL.",
    "ja": "macOS キーチェーンから `{0}` を読み取れませんでした ({1})。拒否した場合は再実行して「常に許可」を選ぶか、`agx login --clipboard` を使用してください。",
    "ko": "macOS 키체인에서 `{0}`을(를) 읽지 못했습니다 ({1}). 팝업을 거부했다면 다시 실행해 '항상 허용'을 클릭하거나 `agx login --clipboard`를 사용하세요.",
    "es": "No se pudo leer `{0}` del llavero de macOS ({1}). Reintenta eligiendo 'Permitir siempre' o usa `agx login --clipboard`.",
    "fr": "Impossible de lire `{0}` depuis le trousseau macOS ({1}). Relancez en cliquant sur « Toujours autoriser » ou utilisez `agx login --clipboard`.",
    "de": "`{0}` konnte nicht aus dem macOS-Schlüsselbund gelesen werden ({1}). Erneut ausführen und „Immer erlauben“ wählen oder `agx login --clipboard` nutzen."
  },
  "未能从分享链接读取会话标题 ({0})。请确认链接可公开访问，或先在浏览器打开后直接传入地址栏中的会话 URL。": {
    "en": "Could not read conversation title from share link ({0}). Confirm the link is publicly accessible, or open it in your browser and pass the full conversation URL.",
    "ja": "共有リンクから会話タイトルを取得できませんでした ({0})。公開リンクか確認するか、ブラウザで開いた後のアドレス欄 URL を指定してください。",
    "ko": "공유 링크에서 대화 제목을 읽지 못했습니다 ({0}). 공개 링크인지 확인하거나 브라우저에서 연 뒤 주소창의 대화 URL을 전달하세요.",
    "es": "No se pudo leer el título desde el enlace compartido ({0}). Verifica que sea público o ábrelo en el navegador y pasa su URL.",
    "fr": "Impossible de lire le titre depuis le lien partagé ({0}). Vérifiez l'accès public ou passez l'URL ouverte dans le navigateur.",
    "de": "Titel konnte nicht vom Share-Link gelesen werden ({0}). Prüfen Sie die Freigabe oder übergeben Sie die geöffnete Browser-URL."
  },
  "未能从输入中解析出有效 Google 登录 Cookie（共 {0} 字符 / {1} 行）。请确认在已登录的 gemini.google.com 页面打开开发者工具 Network 面板，选中发往 gemini.google.com 的请求，右键 Copy -> Copy as cURL。": {
    "en": "Could not parse valid Google login cookies from input ({0} chars / {1} lines). In an authenticated `gemini.google.com` tab, open DevTools -> Network, right-click a `gemini.google.com` request, and select `Copy -> Copy as cURL`.",
    "ja": "入力から有効な Google ログイン Cookie を解析できませんでした（{0} 文字 / {1} 行）。ログイン済みの `gemini.google.com` で Network パネルからリクエストを右クリックし、`Copy -> Copy as cURL` を選択してください。",
    "ko": "입력에서 유효한 Google 로그인 Cookie를 파싱하지 못했습니다 ({0}자 / {1}줄). 로그인된 `gemini.google.com`의 Network 탭에서 요청을 우클릭해 `Copy -> Copy as cURL`을 선택하세요.",
    "es": "No se pudieron extraer cookies válidas de Google ({0} caracteres / {1} líneas). En `gemini.google.com` autenticado usa Network -> `Copy -> Copy as cURL`.",
    "fr": "Aucun cookie Google valide trouvé ({0} caractères / {1} lignes). Sur `gemini.google.com` connecté, faites `Copy -> Copy as cURL` dans l'onglet Network.",
    "de": "Keine gültigen Google-Login-Cookies erkannt ({0} Zeichen / {1} Zeilen). Auf `gemini.google.com` im Tab Network `Copy -> Copy as cURL` wählen."
  },
  "未能停止 PID {0}，请手动检查该进程。": {
    "en": "Could not terminate PID {0}; please inspect the process manually."
  },
  "未解析到有效 JSON 帧，原始响应片段: {0}": {
    "en": "No valid JSON frames parsed; raw response snippet: {0}"
  },
  "本地 MCP URL: {0}": {
    "en": "Local MCP URL:  {0}",
    "ja": "ローカル MCP URL: {0}",
    "ko": "로컬 MCP URL: {0}",
    "es": "URL MCP local:   {0}",
    "fr": "URL MCP locale : {0}",
    "de": "Lokale MCP-URL:      {0}"
  },
  "本地 Streamable HTTP: {0}": {
    "en": "Local Streamable HTTP: {0}",
    "ja": "ローカル Streamable HTTP: {0}",
    "ko": "로컬 Streamable HTTP: {0}",
    "es": "Streamable HTTP local: {0}",
    "fr": "Streamable HTTP local : {0}",
    "de": "Lokales Streamable HTTP: {0}"
  },
  "本机 {0}": {
    "en": "local {0}",
    "ja": "ローカル {0}",
    "ko": "로컬 {0}",
    "es": "{0} local",
    "fr": "{0} local",
    "de": "lokales {0}"
  },
  "本机 {0} ": {
    "en": "local {0} ",
    "ja": "ローカル {0} ",
    "ko": "로컬 {0} ",
    "es": "{0} local ",
    "fr": "{0} local ",
    "de": "lokales {0} "
  },
  "本机 {0} 可用 Profile 列表 ({1} 个)": {
    "en": "Local {0} Browser Profiles ({1} found)",
    "ja": "ローカル {0} プロファイル一覧 ({1} 件)",
    "ko": "로컬 {0} 사용 가능 프로필 목록 ({1}개)",
    "es": "Perfiles disponibles en {0} local ({1})",
    "fr": "Profils disponibles dans {0} local ({1})",
    "de": "Verfügbare lokale {0}-Profile ({1})"
  },
  "本次交互记录 ({0} 轮)": {
    "en": "Session History ({0} turns)",
    "ja": "今回の会話履歴 ({0} ターン)",
    "ko": "이번 세션 대화 기록 ({0}턴)",
    "es": "Historial de sesión ({0} turnos)",
    "fr": "Historique de session ({0} tours)",
    "de": "Sitzungsverlauf ({0} Runden)"
  },
  "权限范围:      {0} | 过期时间(UTC): {1} (TTL={2})": {
    "en": "Scope:         {0} | Expires (UTC): {1} (TTL={2})",
    "ja": "権限範囲:      {0} | 有効期限(UTC): {1} (TTL={2})",
    "ko": "권한 범위:     {0} | 만료 시각(UTC): {1} (TTL={2})",
    "es": "Alcance:       {0} | Expira (UTC): {1} (TTL={2})",
    "fr": "Portée :       {0} | Expire (UTC) : {1} (TTL={2})",
    "de": "Berechtigung:  {0} | Ablauf (UTC): {1} (TTL={2})"
  },
  "核心会话 Cookie: {0}": {
    "en": "Core session cookies: {0}",
    "ja": "コアセッション Cookie: {0}",
    "ko": "핵심 세션 Cookie: {0}",
    "es": "Cookies de sesión principales: {0}",
    "fr": "Cookies de session clés : {0}",
    "de": "Kern-Sitzungs-Cookies: {0}"
  },
  "核心登录 Cookie: {0}": {
    "en": "Core login cookies: {0}",
    "ja": "コアログイン Cookie: {0}",
    "ko": "핵심 로그인 Cookie: {0}",
    "es": "Cookies de inicio de sesión: {0}",
    "fr": "Cookies de connexion clés : {0}",
    "de": "Kern-Login-Cookies: {0}"
  },
  "检测到发往 {0} 的 cURL 命令，但其中未包含 Cookie（`-b` 或 `-H 'cookie:'`）。请改选发往 gemini.google.com 的主页面或接口请求再点 Copy -> Copy as cURL。": {
    "en": "Detected cURL command to {0}, but it contains no cookies (`-b` or `-H 'cookie:'`). Pick a main page or API request to `gemini.google.com` and select `Copy -> Copy as cURL`.",
    "ja": "{0} 宛の cURL コマンドを検出しましたが Cookie が含まれていません。`gemini.google.com` 宛のリクエストを選択して `Copy -> Copy as cURL` を実行してください。",
    "ko": "{0}로 향하는 cURL 명령이 감지되었으나 Cookie(`-b` 또는 `-H 'cookie:'`)가 없습니다. `gemini.google.com` 요청을 선택해 `Copy -> Copy as cURL`을 실행하세요.",
    "es": "Se detectó un cURL hacia {0} sin cookies. Elige una petición a `gemini.google.com` y haz `Copy -> Copy as cURL`.",
    "fr": "Commande cURL vers {0} sans cookies détectée. Sélectionnez une requête `gemini.google.com` puis `Copy -> Copy as cURL`.",
    "de": "cURL-Befehl an {0} enthält keine Cookies. Bitte eine Anfrage an `gemini.google.com` wählen und `Copy -> Copy as cURL` kopieren."
  },
  "检测到本地会话: {0}/{1} ({2}{3}, {4} 键)，正在自动连接...": {
    "en": "Detected local session: {0}/{1} ({2}{3}, {4} keys); connecting automatically...",
    "ja": "ローカルセッションを検出: {0}/{1} ({2}{3}, {4} キー)、自動接続中...",
    "ko": "로컬 세션 감지됨: {0}/{1} ({2}{3}, {4}개 키), 자동 연결 중...",
    "es": "Sesión local detectada: {0}/{1} ({2}{3}, {4} claves); conectando automáticamente...",
    "fr": "Session locale détectée : {0}/{1} ({2}{3}, {4} clés) ; connexion automatique...",
    "de": "Lokale Sitzung erkannt: {0}/{1} ({2}{3}, {4} Schlüssel); verbinde automatisch..."
  },
  "模型 / 强度: {0} | effort={1} | thinking={2}": {
    "en": "Model / Effort:  {0} | effort={1} | thinking={2}",
    "ja": "モデル / 強度:   {0} | effort={1} | thinking={2}",
    "ko": "모델 / 강도:     {0} | effort={1} | thinking={2}",
    "es": "Modelo / Nivel:  {0} | effort={1} | thinking={2}",
    "fr": "Modèle / Effort: {0} | effort={1} | thinking={2}",
    "de": "Modell / Stufe:  {0} | effort={1} | thinking={2}"
  },
  "模型={0} | effort={1} | mode={2}": {
    "en": "model={0} | effort={1} | mode={2}",
    "ja": "モデル={0} | effort={1} | mode={2}",
    "ko": "모델={0} | effort={1} | mode={2}",
    "es": "modelo={0} | effort={1} | mode={2}",
    "fr": "modèle={0} | effort={1} | mode={2}",
    "de": "Modell={0} | effort={1} | mode={2}"
  },
  "模型={0} | effort={1} | mode={2} | feature={3}": {
    "en": "model={0} | effort={1} | mode={2} | feature={3}",
    "ja": "モデル={0} | effort={1} | mode={2} | feature={3}",
    "ko": "모델={0} | effort={1} | mode={2} | feature={3}",
    "es": "modelo={0} | effort={1} | mode={2} | feature={3}",
    "fr": "modèle={0} | effort={1} | mode={2} | feature={3}",
    "de": "Modell={0} | effort={1} | mode={2} | feature={3}"
  },
  "模型={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}": {
    "en": "model={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "ja": "モデル={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "ko": "모델={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "es": "modelo={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "fr": "modèle={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "de": "Modell={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}"
  },
  "模型={0}{1} {2} effort={3} {4} 通道={5} {6} Agent={7}": {
    "en": "model={0}{1} {2} effort={3} {4} transport={5} {6} Agent={7}",
    "ja": "モデル={0}{1} {2} effort={3} {4} チャネル={5} {6} Agent={7}",
    "ko": "모델={0}{1} {2} effort={3} {4} 채널={5} {6} Agent={7}",
    "es": "modelo={0}{1} {2} effort={3} {4} canal={5} {6} Agent={7}",
    "fr": "modèle={0}{1} {2} effort={3} {4} canal={5} {6} Agent={7}",
    "de": "Modell={0}{1} {2} effort={3} {4} Kanal={5} {6} Agent={7}"
  },
  "模拟 GCP Project ID（默认 {0}）": {
    "en": "Simulated GCP Project ID (default: {0})",
    "ja": "擬似 GCP Project ID（既定: {0}）",
    "ko": "시뮬레이션 GCP Project ID (기본값: {0})",
    "es": "Project ID de GCP simulado (por defecto: {0})",
    "fr": "Project ID GCP simulé (défaut : {0})",
    "de": "Simulierte GCP-Project-ID (Standard: {0})"
  },
  "模拟 Vertex Location（默认 {0}）": {
    "en": "Simulated Vertex Location (default: {0})",
    "ja": "擬似 Vertex Location（既定: {0}）",
    "ko": "시뮬레이션 Vertex Location (기본값: {0})",
    "es": "Location de Vertex simulada (por defecto: {0})",
    "fr": "Location Vertex simulée (défaut : {0})",
    "de": "Simulierte Vertex-Location (Standard: {0})"
  },
  "正在加载网页会话 {0}…": {
    "en": "Loading web session {0}…",
    "ja": "Web セッション {0} を読み込み中…",
    "ko": "웹 세션 {0} 불러오는 중…",
    "es": "Cargando sesión web {0}…",
    "fr": "Chargement de la session web {0}…",
    "de": "Web-Sitzung {0} wird geladen…"
  },
  "正在实时监听剪贴板（最多等待 {0} 秒，按 Ctrl+C 可随时取消）...": {
    "en": "Watching clipboard live (waiting up to {0}s; press Ctrl+C anytime to cancel)...",
    "ja": "クリップボードを監視中（最大 {0} 秒、Ctrl+C でいつでもキャンセル可能）...",
    "ko": "클립보드 실시간 감시 중 (최대 {0}초 대기, 언제든 Ctrl+C로 취소 가능)...",
    "es": "Escuchando portapapeles en vivo (hasta {0} s; Ctrl+C para cancelar)...",
    "fr": "Surveillance du presse-papiers (jusqu'à {0} s ; Ctrl+C pour annuler)...",
    "de": "Zwischenablage wird überwacht (max. {0} s; jederzeit mit Ctrl+C abbrechen)..."
  },
  "正在扫描{0}浏览器的 Google 登录会话 (仅只读 .google.com 白名单键)...": {
    "en": "Scanning {0}browser for Google login session (read-only `.google.com` allowlisted cookies)...",
    "ja": "{0}ブラウザの Google ログイン状態を走査中（`.google.com` 許可キーのみ読取専用）...",
    "ko": "{0}브라우저의 Google 로그인 세션 스캔 중 (`.google.com` 허용 키만 읽기 전용)...",
    "es": "Escaneando navegador {0}en busca de sesión Google (solo lectura de `.google.com`)...",
    "fr": "Analyse du navigateur {0}pour la session Google (lecture seule `.google.com`)...",
    "de": "Scanne {0}Browser nach Google-Anmeldung (schreibgeschützt auf `.google.com`)..."
  },
  "正在抓取页面配置 ({0})...": {
    "en": "Fetching page configuration ({0})...",
    "ja": "ページ設定を取得中 ({0})...",
    "ko": "페이지 설정 가져오는 중 ({0})...",
    "es": "Obteniendo configuración de página ({0})...",
    "fr": "Récupération de la config page ({0})...",
    "de": "Seitenkonfiguration wird geladen ({0})..."
  },
  "正在拉取最近 {0} 轮更早的历史对话…": {
    "en": "Fetching {0} earlier conversation turns…",
    "ja": "直近 {0} ターンの古い履歴を取得中…",
    "ko": "이전 대화 {0}턴 불러오는 중…",
    "es": "Cargando {0} turnos anteriores…",
    "fr": "Chargement de {0} tours plus anciens…",
    "de": "Lade {0} ältere Gesprächsrunden…"
  },
  "正在自动扫描{0}浏览器的 Google 登录态 (仅读取 .google.com 会话键)...": {
    "en": "Auto-scanning {0}browser for Google login session (reading `.google.com` session keys only)...",
    "ja": "{0}ブラウザの Google ログイン状態を自動スキャン中（`.google.com` セッションキーのみ読取）...",
    "ko": "{0}브라우저의 Google 로그인 세션 자동 스캔 중 (`.google.com` 세션 키만 읽기)...",
    "es": "Auto-escaneando navegador {0}para sesión de Google (solo claves `.google.com`)...",
    "fr": "Scan automatique du navigateur {0}pour la session Google (clés `.google.com` uniquement)...",
    "de": "Automatischer Scan von {0}Browser nach Google-Sitzung (nur `.google.com`-Schlüssel)..."
  },
  "正在获取 GraphQL XSRF 令牌 ({0}/graphql/xsrfToken)...": {
    "en": "Fetching GraphQL XSRF token ({0}/graphql/xsrfToken)...",
    "ja": "GraphQL XSRF トークンを取得中 ({0}/graphql/xsrfToken)...",
    "ko": "GraphQL XSRF 토큰 가져오는 중 ({0}/graphql/xsrfToken)...",
    "es": "Obteniendo token XSRF GraphQL ({0}/graphql/xsrfToken)...",
    "fr": "Récupération du jeton XSRF GraphQL ({0}/graphql/xsrfToken)...",
    "de": "GraphQL-XSRF-Token wird abgerufen ({0}/graphql/xsrfToken)..."
  },
  "正在解析并加载会话 {0}…": {
    "en": "Resolving and loading session {0}…",
    "ja": "セッション {0} を解析・読み込み中…",
    "ko": "세션 {0} 확인 및 불러오는 중…",
    "es": "Resolviendo y cargando sesión {0}…",
    "fr": "Résolution et chargement de la session {0}…",
    "de": "Sitzung {0} wird aufgelöst und geladen…"
  },
  "步骤 {0}": {
    "en": "Step {0}",
    "ja": "ステップ {0}",
    "ko": "단계 {0}",
    "es": "Paso {0}",
    "fr": "Étape {0}",
    "de": "Schritt {0}"
  },
  "流式无响应空闲超时秒数（默认读取 network.stream_timeout 或 {0}；持续收到思考或正文期间自动续期）": {
    "en": "Stream idle timeout in seconds (defaults to `network.stream_timeout` or {0}; auto-renews during active thoughts/text)",
    "ja": "ストリーム無応答タイムアウト秒数（既定は `network.stream_timeout` または {0}。思考・本文受信中は自動延長）",
    "ko": "스트리밍 무응답 유휴 타임아웃 초 (기본 `network.stream_timeout` 또는 {0}; 사고/본문 수신 중 자동 연장)",
    "es": "Tiempo de inactividad del stream en segundos (`network.stream_timeout` o {0}; autorrenovable)",
    "fr": "Délai d'inactivité du flux en secondes (`network.stream_timeout` ou {0} ; renouvelé en activité)",
    "de": "Stream-Idle-Timeout in Sekunden (`network.stream_timeout` oder {0}; verlängert sich bei Aktivität)"
  },
  "流式空闲超时已更新 -> {0}s（活跃输出自动续期）": {
    "en": "Stream idle timeout updated -> {0}s (auto-renews during active output)",
    "ja": "ストリーム無通信タイムアウトを更新 -> {0}s（出力中は自動延長）",
    "ko": "스트리밍 유휴 타임아웃 업데이트됨 -> {0}s (활성 출력 중 자동 연장)",
    "es": "Tiempo de inactividad actualizado -> {0}s (autorrenovable)",
    "fr": "Délai d'inactivité mis à jour -> {0}s (renouvellement auto)",
    "de": "Stream-Idle-Timeout aktualisiert -> {0}s (Auto-Verlängerung aktiv)"
  },
  "流式请求达到 {0}s 超时限制。": {
    "en": "Streaming request reached {0}s timeout limit.",
    "ja": "ストリーミングリクエストが {0}s のタイムアウトに達しました。",
    "ko": "스트리밍 요청이 {0}s 타임아웃 한도에 도달했습니다.",
    "es": "La petición en streaming alcanzó el límite de {0} s.",
    "fr": "La requête de flux a atteint le délai max de {0} s.",
    "de": "Streaming-Anfrage hat das Timeout von {0} s erreicht."
  },
  "流式连接达到 {0}s 超时限制，上方为已捕获的部分结果": {
    "en": "Stream reached {0}s timeout limit; partial output captured above",
    "ja": "ストリームが {0}s のタイムアウトに達しました（上記は取得済みの部分結果）",
    "ko": "스트리밍이 {0}s 타임아웃에 도달했습니다 (위는 캡처된 부분 결과)",
    "es": "El stream alcanzó el límite de {0} s; arriba se muestra el resultado parcial",
    "fr": "Le flux a atteint la limite de {0} s ; résultat partiel affiché ci-dessus",
    "de": "Stream hat das {0}s-Timeout erreicht; oben steht das bisherige Teilergebnis"
  },
  "流式连接连续 {0}s 无新帧响应超时（可用 /timeout <秒数> 调大）": {
    "en": "Stream idle timeout after {0}s without new frames (increase with `/timeout <seconds>`)",
    "ja": "{0}s 連続で新規フレームがなくタイムアウトしました（`/timeout <秒数>` で拡大可能）",
    "ko": "{0}s 동안 새 프레임이 없어 스트림 타임아웃됨 (`/timeout <초>`로 늘릴 수 있음)",
    "es": "Tiempo agotado tras {0} s sin nuevos fotogramas (auméntalo con `/timeout <seg>`)",
    "fr": "Délai dépassé après {0} s sans nouvelle trame (augmentez via `/timeout <sec>`)",
    "de": "Timeout nach {0} s ohne neue Frames (mit `/timeout <Sek>` erhöhen)"
  },
  "父坐标: requestId={0} · responseId={1}": {
    "en": "Parent coordinates: requestId={0} · responseId={1}",
    "ja": "親座標: requestId={0} · responseId={1}",
    "ko": "부모 좌표: requestId={0} · responseId={1}",
    "es": "Coordenadas padre: requestId={0} · responseId={1}",
    "fr": "Coordonnées parentes : requestId={0} · responseId={1}",
    "de": "Elternkoordinaten: requestId={0} · responseId={1}"
  },
  "登录状态: {0}": {
    "en": "Auth status: {0}",
    "ja": "ログイン状態: {0}",
    "ko": "로그인 상태: {0}",
    "es": "Estado de sesión: {0}",
    "fr": "État de connexion : {0}",
    "de": "Anmeldestatus: {0}"
  },
  "登录状态: {0} | 实时模型: {1} 个 | 同步时间: {2}": {
    "en": "Auth: {0} | Live models: {1} | Synced: {2}",
    "ja": "ログイン: {0} | モデル数: {1} | 同期日時: {2}",
    "ko": "로그인 상태: {0} | 실시간 모델: {1}개 | 동기화: {2}",
    "es": "Sesión: {0} | Modelos: {1} | Sincronizado: {2}",
    "fr": "Connexion : {0} | Modèles : {1} | Synchro : {2}",
    "de": "Login: {0} | Live-Modelle: {1} | Sync: {2}"
  },
  "监听地址（默认 {0} 仅本地回环）": {
    "en": "Bind address (default: {0}, loopback only)",
    "ja": "待受アドレス（既定: {0} ローカルループバックのみ）",
    "ko": "바인드 주소 (기본값: {0}, 로컬 루프백 전용)",
    "es": "Dirección de escucha (por defecto: {0}, solo loopback)",
    "fr": "Adresse d'écoute (défaut : {0}, loopback uniquement)",
    "de": "Bind-Adresse (Standard: {0}, nur Loopback)"
  },
  "监听地址（默认 {0}）": {
    "en": "Bind address (default: {0})",
    "ja": "待受アドレス（既定: {0}）",
    "ko": "바인드 주소 (기본값: {0})",
    "es": "Dirección de escucha (por defecto: {0})",
    "fr": "Adresse d'écoute (défaut : {0})",
    "de": "Bind-Adresse (Standard: {0})"
  },
  "监听端口失败: {0}（可指定其他端口，如 /gw start 18081）": {
    "en": "Failed to bind port: {0} (specify another port, e.g. `/gw start 18081`)",
    "ja": "ポート待受に失敗: {0}（別ポートを指定してください。例: `/gw start 18081`）",
    "ko": "포트 리스닝 실패: {0} (다른 포트를 지정하세요, 예: `/gw start 18081`)",
    "es": "Error al abrir puerto: {0} (indica otro puerto, ej. `/gw start 18081`)",
    "fr": "Échec d'écoute du port : {0} (essayez un autre port, ex. `/gw start 18081`)",
    "de": "Port-Bindung fehlgeschlagen: {0} (anderen Port wählen, z. B. `/gw start 18081`)"
  },
  "监听端口（默认 {0}）": {
    "en": "Listen port (default: {0})",
    "ja": "待受ポート（既定: {0}）",
    "ko": "리스닝 포트 (기본값: {0})",
    "es": "Puerto de escucha (por defecto: {0})",
    "fr": "Port d'écoute (défaut : {0})",
    "de": "Listen-Port (Standard: {0})"
  },
  "监听端口（默认 {0}，可通过 `agx config set mcp_http.port` 修改）": {
    "en": "Listen port (default: {0}; customizable via `agx config set mcp_http.port`)",
    "ja": "待受ポート（既定: {0}、`agx config set mcp_http.port` で変更可）",
    "ko": "리스닝 포트 (기본값: {0}, `agx config set mcp_http.port`로 변경 가능)",
    "es": "Puerto de escucha (por defecto: {0}; editable con `agx config set mcp_http.port`)",
    "fr": "Port d'écoute (défaut : {0} ; modifiable via `agx config set mcp_http.port`)",
    "de": "Listen-Port (Standard: {0}; änderbar per `agx config set mcp_http.port`)"
  },
  "目标 '{0}' 为 GUI 设置项或推荐零污染启动（`agx launch {1}`），不直接改写其全局文件；下方为即用配置：": {
    "en": "Target '{0}' uses GUI settings or zero-pollution launch (`agx launch {1}`) without modifying global files; ready-to-use config below:",
    "ja": "'{0}' は GUI 設定または分離起動（`agx launch {1}`）推奨のためグローバルファイルを書き換えません。以下の設定を使用してください：",
    "ko": "대상 '{0}'은(는) GUI 설정 또는 무오염 실행(`agx launch {1}`)을 권장하여 전역 파일을 직접 수정하지 않습니다. 아래 설정을 사용하세요:",
    "es": "'{0}' usa ajustes GUI o inicio aislado (`agx launch {1}`) sin modificar archivos globales; configuración lista abajo:",
    "fr": "'{0}' utilise une interface graphique ou un lancement isolé (`agx launch {1}`) sans modifier les fichiers globaux :",
    "de": "'{0}' nutzt GUI-Einstellungen oder isolierten Start (`agx launch {1}`) ohne globale Dateien zu ändern:"
  },
  "目标 '{0}' 未写入持久配置文件，无需回滚。": {
    "en": "Target '{0}' does not modify persistent config files; no rollback needed.",
    "ja": "'{0}' は永続設定ファイルを変更しないため、ロールバックは不要です。",
    "ko": "대상 '{0}'은(는) 영구 설정 파일을 수정하지 않으므로 롤백이 필요 없습니다.",
    "es": "'{0}' no escribe archivos persistentes; no requiere reversión.",
    "fr": "'{0}' n'écrit pas de fichier persistant ; aucune annulation requise.",
    "de": "'{0}' schreibt keine dauerhaften Konfigurationsdateien; kein Rollback nötig."
  },
  "端到端 {0} t/s": {
    "en": "e2e {0} t/s",
    "ja": "全体 {0} t/s",
    "ko": "종단간 {0} t/s",
    "es": "total {0} t/s",
    "fr": "global {0} t/s",
    "de": "E2E {0} t/s"
  },
  "等待超时（{0} 秒）：未在剪贴板检测到包含 Google 登录态的有效 Cookie/cURL。": {
    "en": "Timed out ({0}s): no valid authenticated Google Cookie/cURL detected in clipboard.",
    "ja": "待機タイムアウト（{0} 秒）：クリップボードに有効な Google ログイン Cookie/cURL が検出されませんでした。",
    "ko": "대기 시간 초과({0}초): 클립보드에서 유효한 Google 로그인 Cookie/cURL이 감지되지 않았습니다.",
    "es": "Tiempo agotado ({0} s): no se detectó Cookie/cURL válida de Google en el portapapeles.",
    "fr": "Délai expiré ({0} s) : aucun Cookie/cURL Google valide détecté dans le presse-papiers.",
    "de": "Zeitüberschreitung ({0} s): keine gültigen Google-Login-Cookies/cURL in der Zwischenablage erkannt."
  },
  "类别别名: {0}": {
    "en": "Tier aliases: {0}",
    "ja": "カテゴリ別名: {0}",
    "ko": "등급 별칭: {0}",
    "es": "Alias de categoría: {0}",
    "fr": "Alias de catégorie : {0}",
    "de": "Kategorie-Aliase: {0}"
  },
  "经典行式 REPL 不托管后台服务；请在全屏 TUI (`agx`) 中运行 `/gw start`，或在终端执行 `agx gateway start`（默认端口 {0}）。": {
    "en": "Classic line REPL does not host background services; run `/gw start` inside full-screen TUI (`agx`) or `agx gateway start` in terminal (default port {0}).",
    "ja": "従来の行入力 REPL はバックグラウンドサービスをホストしません。フルスクリーン TUI (`agx`) で `/gw start`、または `agx gateway start`（既定ポート {0}）を実行してください。",
    "ko": "클래식 줄 단위 REPL은 백그라운드 서비스를 호스팅하지 않습니다. 풀스크린 TUI(`agx`)에서 `/gw start`를 실행하거나 터미널에서 `agx gateway start`(기본 포트 {0})를 실행하세요.",
    "es": "El REPL clásico no aloja servicios; usa `/gw start` en la TUI (`agx`) o `agx gateway start` (puerto {0}).",
    "fr": "Le REPL classique n'héberge pas de démon ; lancez `/gw start` dans le TUI (`agx`) ou `agx gateway start` (port {0}).",
    "de": "Das klassische REPL hostet keinen Dienst; `/gw start` im Vollbild-TUI (`agx`) oder `agx gateway start` (Port {0}) nutzen."
  },
  "绑定来源网段:  {0}": {
    "en": "Bound IP/CIDR: {0}",
    "ja": "許可送信元IP:  {0}",
    "ko": "허용 소스 대역: {0}",
    "es": "IP/CIDR origen: {0}",
    "fr": "IP/CIDR lié :  {0}",
    "de": "Quell-IP/CIDR: {0}"
  },
  "续聊 {0}": {
    "en": "resumed {0}",
    "ja": "再開 {0}",
    "ko": "이어하기 {0}",
    "es": "retomada {0}",
    "fr": "reprise {0}",
    "de": "fortges. {0}"
  },
  "续聊:{0}": {
    "en": "resume:{0}",
    "ja": "再開:{0}",
    "ko": "이어하기:{0}",
    "es": "retomar:{0}",
    "fr": "reprise:{0}",
    "de": "Fortsetz.:{0}"
  },
  "编号超出范围（可选 1-{0}）。": {
    "en": "Index out of range (valid: 1-{0}).",
    "ja": "番号が範囲外です（1〜{0} を指定）。",
    "ko": "번호가 범위를 벗어났습니다 (1-{0}).",
    "es": "Número fuera de rango (1-{0}).",
    "fr": "Numéro hors limites (1-{0}).",
    "de": "Nummer außerhalb des Bereichs (1-{0})."
  },
  "网关命令执行失败: {0}": {
    "en": "Gateway command failed: {0}",
    "ja": "ゲートウェイコマンド失敗: {0}",
    "ko": "게이트웨이 명령 실패: {0}",
    "es": "Error en comando de pasarela: {0}",
    "fr": "Échec de la commande passerelle : {0}",
    "de": "Gateway-Befehl fehlgeschlagen: {0}"
  },
  "网关状态: {0} (bind={1}:{2})": {
    "en": "Gateway status: {0} (bind={1}:{2})",
    "ja": "ゲートウェイ状態: {0} (bind={1}:{2})",
    "ko": "게이트웨이 상태: {0} (bind={1}:{2})",
    "es": "Estado de pasarela: {0} (bind={1}:{2})",
    "fr": "État passerelle : {0} (bind={1}:{2})",
    "de": "Gateway-Status: {0} (bind={1}:{2})"
  },
  "翻输入 · {0}": {
    "en": " input hist · {0}",
    "ja": " 入力履歴 · {0}",
    "ko": " 입력 기록 · {0}",
    "es": " hist. entrada · {0}",
    "fr": " hist. saisie · {0}",
    "de": " Eingabeverl. · {0}"
  },
  " 翻输入 · {0}": {
    "en": " input hist · {0}",
    "ja": " 入力履歴 · {0}",
    "ko": " 입력 기록 · {0}",
    "es": " hist. entrada · {0}",
    "fr": " hist. saisie · {0}",
    "de": " Eingabeverl. · {0}"
  },
  "自动扫描本地 Chrome 未命中 ({0})，已回退至剪贴板捕获模式...": {
    "en": "Local Chrome auto-scan did not find an active session ({0}); falling back to clipboard capture mode...",
    "ja": "ローカル Chrome 自動スキャンで未検出 ({0}) のため、クリップボード取得モードに切り替えます...",
    "ko": "로컬 Chrome 자동 스캔 미감지({0}); 클립보드 캡처 모드로 전환합니다...",
    "es": "Escaneo local de Chrome sin coincidencias ({0}); cambiando al modo portapapeles...",
    "fr": "Scan Chrome local sans résultat ({0}) ; basculement vers la capture presse-papiers...",
    "de": "Lokaler Chrome-Scan ohne Treffer ({0}); Wechsel zur Zwischenablage-Erfassung..."
  },
  "获取到 {0} 列表 ({1} 条):": {
    "en": "Fetched {0} ({1} items):",
    "ja": "{0} 一覧を取得しました ({1} 件):",
    "ko": "{0} 목록 조회됨 ({1}개):",
    "es": "Lista de {0} obtenida ({1} elementos):",
    "fr": "Liste des {0} récupérée ({1} éléments) :",
    "de": "{0}-Liste abgerufen ({1} Einträge):"
  },
  "解析目标会话失败: {0}": {
    "en": "Failed to resolve target conversation: {0}",
    "ja": "対象セッションの解析に失敗: {0}",
    "ko": "대상 세션 해석 실패: {0}",
    "es": "Error al resolver la conversación: {0}",
    "fr": "Échec de résolution de la conversation : {0}",
    "de": "Zielsitzung konnte nicht aufgelöst werden: {0}"
  },
  "解码 {0} t/s": {
    "en": "decode {0} t/s",
    "ja": "デコード {0} t/s",
    "ko": "디코드 {0} t/s",
    "es": "decod. {0} t/s",
    "fr": "décod. {0} t/s",
    "de": "Decode {0} t/s"
  },
  "解码 {0} t/s (峰值 {1})": {
    "en": "decode {0} t/s (peak {1})",
    "ja": "デコード {0} t/s (ピーク {1})",
    "ko": "디코드 {0} t/s (피크 {1})",
    "es": "decod. {0} t/s (pico {1})",
    "fr": "décod. {0} t/s (pic {1})",
    "de": "Decode {0} t/s (Spitze {1})"
  },
  "解码 {0} t/s{1} · 已出 {2} tok ({3}s)": {
    "en": "decode {0} t/s{1} · out {2} tok ({3}s)",
    "ja": "デコード {0} t/s{1} · 出力 {2} tok ({3}s)",
    "ko": "디코드 {0} t/s{1} · 출력 {2} tok ({3}s)",
    "es": "decod. {0} t/s{1} · sal {2} tok ({3}s)",
    "fr": "décod. {0} t/s{1} · sortie {2} tok ({3}s)",
    "de": "Decode {0} t/s{1} · Ausg. {2} tok ({3}s)"
  },
  "警告: {0}达到 {1}s 超时限制，上方为已捕获的部分结果。": {
    "en": "Warning: {0} reached {1}s timeout limit; partial results captured above.",
    "ja": "警告: {0}が {1}s のタイムアウトに達しました（上記は取得済みの部分結果です）。",
    "ko": "경고: {0}이(가) {1}s 타임아웃에 도달했습니다 (위는 캡처된 부분 결과입니다).",
    "es": "Advertencia: {0} alcanzó el límite de {1} s; arriba están los resultados parciales.",
    "fr": "Attention : {0} a atteint la limite de {1} s ; résultats partiels ci-dessus.",
    "de": "Warnung: {0} hat das {1}s-Timeout erreicht; oben stehen die Teilergebnisse."
  },
  "诊断日志: {0}": {
    "en": "Diagnostic log: {0}"
  },
  "请在下方输入问题 {0} 的自定义回答后按 Enter": {
    "en": "Type your custom answer for Question {0} below and press Enter",
    "ja": "下欄に設問 {0} の自由回答を入力して Enter を押してください",
    "ko": "아래에 문항 {0}의 직접 답변을 입력한 뒤 Enter를 누르세요",
    "es": "Escribe abajo tu respuesta personalizada para la pregunta {0} y pulsa Enter",
    "fr": "Saisissez ci-dessous votre réponse pour la question {0} puis appuyez sur Entrée",
    "de": "Unten eigene Antwort für Frage {0} eingeben und Enter drücken"
  },
  "请审阅上述操作后选择 ({0}，直接回车取消不发送):": {
    "en": "Review the action above and choose ({0}; press Enter to cancel without sending):",
    "ja": "上記の操作を確認して選択してください（{0}、そのまま Enter でキャンセル）:",
    "ko": "위 작업을 검토한 후 선택하세요 ({0}, 그냥 Enter를 누르면 취소):",
    "es": "Revisa la acción anterior y elige ({0}; pulsa Enter para cancelar):",
    "fr": "Vérifiez l'action ci-dessus et choisissez ({0} ; Entrée vide pour annuler) :",
    "de": "Oben stehende Aktion prüfen und wählen ({0}; leeres Enter zum Abbrechen):"
  },
  "请求 {0} 被重定向至 {1}（通常是 Cookie 已失效、需要重新登录或触发 Google 校验页），请在浏览器重新确认已登录 https://gemini.google.com 后再运行 `agx login`。": {
    "en": "Request to {0} redirected to {1} (cookies expired or Google re-auth required); verify you are signed in to https://gemini.google.com in your browser and run `agx login`.",
    "ja": "{0} へのリクエストが {1} にリダイレクトされました（Cookie 期限切れまたは再認証が必要）。ブラウザで https://gemini.google.com のログインを確認後に `agx login` を実行してください。",
    "ko": "{0} 요청이 {1}(으)로 리다이렉트되었습니다(Cookie 만료 또는 재인증 필요). 브라우저에서 https://gemini.google.com 로그인을 확인한 뒤 `agx login`을 실행하세요.",
    "es": "La petición a {0} redirigió a {1} (cookies caducadas); inicia sesión en https://gemini.google.com y ejecuta `agx login`.",
    "fr": "La requête vers {0} a été redirigée vers {1} (cookies expirés) ; vérifiez https://gemini.google.com puis lancez `agx login`.",
    "de": "Anfrage an {0} wurde nach {1} umgeleitet (Cookies abgelaufen); bitte unter https://gemini.google.com anmelden und `agx login` ausführen."
  },
  "请求 {0} 返回异常 HTTP {1}": {
    "en": "Request to {0} returned unexpected HTTP {1}"
  },
  "请求超过 {0}s 超时": {
    "en": "Request timed out after {0}s",
    "ja": "リクエストが {0}s でタイムアウトしました",
    "ko": "요청이 {0}s를 초과하여 타임아웃됨",
    "es": "La petición superó el límite de {0} s",
    "fr": "Délai de requête dépassé ({0} s)",
    "de": "Anfrage-Timeout nach {0} s"
  },
  "请求超过 {0}s 超时且未收到有效 JSON 帧。": {
    "en": "Request timed out after {0}s without receiving any valid JSON frames."
  },
  "请输入有效编号（1-{0}，多项用逗号分隔）。": {
    "en": "Enter valid option number(s) (1-{0}, comma-separated for multiple).",
    "ja": "有効な番号を入力してください（1〜{0}、複数選択はカンマ区切り）。",
    "ko": "유효한 번호를 입력하세요 (1-{0}, 복수 선택은 쉼표로 구분).",
    "es": "Ingresa un número válido (1-{0}, separados por comas para varios).",
    "fr": "Entrez un numéro valide (1-{0}, séparés par des virgules).",
    "de": "Gültige Nummer(n) eingeben (1-{0}, mehrere mit Komma trennen)."
  },
  "请选择 ({0}，0 自定义，q 取消):": {
    "en": "Choose ({0}, 0 custom, q cancel):",
    "ja": "選択してください ({0}、0 自由入力、q キャンセル):",
    "ko": "선택하세요 ({0}, 0 직접 입력, q 취소):",
    "es": "Elige ({0}, 0 personalizado, q cancelar):",
    "fr": "Choisissez ({0}, 0 personnalisé, q annuler) :",
    "de": "Auswählen ({0}, 0 eigene Eingabe, q abbrechen):"
  },
  "请选择编号 (1-{0}，回车取消):": {
    "en": "Select index (1-{0}, Enter to cancel):",
    "ja": "番号を選択してください (1-{0}、Enter でキャンセル):",
    "ko": "번호를 선택하세요 (1-{0}, Enter 취소):",
    "es": "Elige número (1-{0}, Enter para cancelar):",
    "fr": "Choisissez un numéro (1-{0}, Entrée pour annuler) :",
    "de": "Nummer wählen (1-{0}, Enter zum Abbrechen):"
  },
  "读取 @file 附件失败: {0}": {
    "en": "Failed to read `@file` attachment: {0}",
    "ja": "`@file` 添付の読み取りに失敗: {0}",
    "ko": "`@file` 첨부 파일 읽기 실패: {0}",
    "es": "Error al leer adjunto `@file`: {0}",
    "fr": "Échec de lecture de `@file` : {0}",
    "de": "`@file`-Anhang konnte nicht gelesen werden: {0}"
  },
  "账号同步:    {0} | Cookie={1} 键": {
    "en": "Account sync:    {0} | Cookies={1} keys",
    "ja": "アカウント同期:  {0} | Cookie={1} キー",
    "ko": "계정 동기화:     {0} | Cookie={1}개 키",
    "es": "Sinc. cuenta:    {0} | Cookies={1} claves",
    "fr": "Synchro compte : {0} | Cookies={1} clés",
    "de": "Konto-Sync:      {0} | Cookies={1} Schlüssel"
  },
  "账号标识: email={0} | authuser={1} | rpc_prefix={2}": {
    "en": "Account identity: email={0} | authuser={1} | rpc_prefix={2}",
    "ja": "アカウント識別: email={0} | authuser={1} | rpc_prefix={2}",
    "ko": "계정 식별자: email={0} | authuser={1} | rpc_prefix={2}",
    "es": "Identidad de cuenta: email={0} | authuser={1} | rpc_prefix={2}",
    "fr": "Identité du compte : email={0} | authuser={1} | rpc_prefix={2}",
    "de": "Kontoidentität: email={0} | authuser={1} | rpc_prefix={2}"
  },
  "账号标识: email={0} | gaia_id={1} | authuser={2}": {
    "en": "Account identity: email={0} | gaia_id={1} | authuser={2}",
    "ja": "アカウント識別: email={0} | gaia_id={1} | authuser={2}",
    "ko": "계정 식별자: email={0} | gaia_id={1} | authuser={2}",
    "es": "Identidad de cuenta: email={0} | gaia_id={1} | authuser={2}",
    "fr": "Identité du compte : email={0} | gaia_id={1} | authuser={2}",
    "de": "Kontoidentität: email={0} | gaia_id={1} | authuser={2}"
  },
  "轮次数: {0}": {
    "en": "Turns: {0}",
    "ja": "ターン数: {0}",
    "ko": "대화 턴 수: {0}",
    "es": "Turnos: {0}",
    "fr": "Tours : {0}",
    "de": "Runden: {0}"
  },
  "输入 /help 查看全部命令；如需按普通文本发送请用 //{0}": {
    "en": "Type `/help` to view all commands; prefix `//{0}` to send as plain text",
    "ja": "`/help` で全コマンドを表示。通常テキストとして送信する場合は `//{0}` を入力してください",
    "ko": "`/help`로 전체 명령을 확인하세요. 일반 텍스트로 보내려면 `//{0}`을 사용하세요",
    "es": "Escribe `/help` para ver los comandos o `//{0}` para enviar como texto",
    "fr": "Tapez `/help` pour voir les commandes, ou `//{0}` pour envoyer du texte",
    "de": "`/help` für alle Befehle oder `//{0}` für normalen Text eingeben"
  },
  "输入编号接续（输入文字过滤{0} · 回车取消）:": {
    "en": "Enter index to resume (type text to filter{0} · Enter to cancel):",
    "ja": "番号を入力して再開（文字入力で絞り込み{0} · Enter でキャンセル）:",
    "ko": "이어갈 번호 입력 (텍스트 입력 시 필터링{0} · Enter 취소):",
    "es": "Ingresa número para retomar (escribe texto para filtrar{0} · Enter cancelar):",
    "fr": "Numéro à reprendre (tapez du texte pour filtrer{0} · Entrée annuler) :",
    "de": "Nummer zum Fortsetzen eingeben (Text zum Filtern{0} · Enter abbrechen):"
  },
  "运行中 (PID={0})": {
    "en": "running (PID={0})",
    "ja": "稼働中 (PID={0})",
    "ko": "실행 중 (PID={0})",
    "es": "en ejecución (PID={0})",
    "fr": "actif (PID={0})",
    "de": "läuft (PID={0})"
  },
  "运行中 ({0})": {
    "en": "running ({0})",
    "ja": "稼働中 ({0})",
    "ko": "실행 중 ({0})",
    "es": "en ejecución ({0})",
    "fr": "actif ({0})",
    "de": "läuft ({0})"
  },
  "运行状态:     {0} | 绑定={1}:{2}": {
    "en": "Status:       {0} | bind={1}:{2}",
    "ja": "稼働状態:     {0} | bind={1}:{2}",
    "ko": "실행 상태:    {0} | 바인드={1}:{2}",
    "es": "Estado:       {0} | bind={1}:{2}",
    "fr": "État :        {0} | bind={1}:{2}",
    "de": "Status:       {0} | bind={1}:{2}"
  },
  "远程 HTTP MCP 网关已在运行中 ({0}:{1})。": {
    "en": "Remote HTTP MCP gateway is already running ({0}:{1}).",
    "ja": "リモート HTTP MCP ゲートウェイは既に稼働中です ({0}:{1})。",
    "ko": "원격 HTTP MCP 게이트웨이가 이미 실행 중입니다 ({0}:{1}).",
    "es": "La pasarela remota HTTP MCP ya está en ejecución ({0}:{1}).",
    "fr": "La passerelle distante HTTP MCP est déjà active ({0}:{1}).",
    "de": "Remote-HTTP-MCP-Gateway läuft bereits ({0}:{1})."
  },
  "退出 · {0}": {
    "en": " quit · {0}",
    "ja": " 終了 · {0}",
    "ko": " 종료 · {0}",
    "es": " salir · {0}",
    "fr": " quitter · {0}",
    "de": " Beenden · {0}"
  },
  " 退出 · {0}": {
    "en": " quit · {0}",
    "ja": " 終了 · {0}",
    "ko": " 종료 · {0}",
    "es": " salir · {0}",
    "fr": " quitter · {0}",
    "de": " Beenden · {0}"
  },
  "选择 Gemini 网页历史会话 ({0}/{1} 条{2})": {
    "en": "Select Gemini Web Conversation ({0}/{1}{2})",
    "ja": "Gemini Web 履歴セッションを選択 ({0}/{1} 件{2})",
    "ko": "Gemini 웹 대화 기록 선택 ({0}/{1}개{2})",
    "es": "Seleccionar conversación de Gemini Web ({0}/{1}{2})",
    "fr": "Choisir une conversation Gemini Web ({0}/{1}{2})",
    "de": "Gemini-Web-Konversation auswählen ({0}/{1}{2})"
  },
  "通过 agx MCP 调用本机已登录的 Gemini 网页版 Agent/云端容器{0}。长任务请用 agx_task_start + agx_task_status 异步轮询；若状态返回 needs_approval（154 操作确认卡），必须先向用户展示风险与命令原文并取得同意后再调 agx_task_reply(user_confirmed=true)。": {
    "en": "Bridge your locally authenticated Gemini Web Agent / cloud sandbox via agx MCP{0}. Use `agx_task_start` + `agx_task_status` for async long-running tasks; if status is `needs_approval` (154 confirmation card), always show the risk & command details to the user and obtain explicit consent before calling `agx_task_reply(user_confirmed=true)`.",
    "ja": "ローカルでログイン済みの Gemini Web Agent / クラウドコンテナを agx MCP 経由で呼び出します{0}。長時間タスクは `agx_task_start` + `agx_task_status` を使用し、`needs_approval`（154 確認カード）時は必ずユーザーにリスクとコマンドを提示して同意を得てから `agx_task_reply(user_confirmed=true)` を呼んでください。",
    "ko": "로컬에 로그인된 Gemini 웹 Agent/클라우드 컨테이너를 agx MCP로 호출합니다{0}. 장시간 작업은 `agx_task_start` + `agx_task_status`로 비동기 폴링하며, `needs_approval`(154 확인 카드) 반환 시 반드시 사용자에게 위험과 명령을 보여주고 동의를 얻은 후 `agx_task_reply(user_confirmed=true)`를 호출하세요.",
    "es": "Conecta con tu Gemini Web Agent autenticado mediante agx MCP{0}. Usa `agx_task_start` + `agx_task_status` en tareas largas; ante `needs_approval` (tarjeta 154), muestra los riesgos al usuario antes de `agx_task_reply(user_confirmed=true)`.",
    "fr": "Appelle Gemini Web Agent connecté localement via agx MCP{0}. Utilisez `agx_task_start` + `agx_task_status` pour les tâches longues ; en cas de `needs_approval` (carte 154), demandez l'accord explicite de l'utilisateur avant `agx_task_reply(user_confirmed=true)`.",
    "de": "Ruft den lokal angemeldeten Gemini Web Agent über agx MCP auf{0}. Für lange Aufgaben `agx_task_start` + `agx_task_status` nutzen; bei `needs_approval` (154-Karte) erst nach ausdrücklicher Nutzerfreigabe `agx_task_reply(user_confirmed=true)` aufrufen."
  },
  "通道 / 排版: mode={0} | feature={1} | markdown={2}": {
    "en": "Channel / Format: mode={0} | feature={1} | markdown={2}",
    "ja": "チャネル / 整形: mode={0} | feature={1} | markdown={2}",
    "ko": "채널 / 포맷:     mode={0} | feature={1} | markdown={2}",
    "es": "Canal / Formato: mode={0} | feature={1} | markdown={2}",
    "fr": "Canal / Format : mode={0} | feature={1} | markdown={2}",
    "de": "Kanal / Format:  mode={0} | feature={1} | markdown={2}"
  },
  "通道: {0}   排版: {1}": {
    "en": "transport: {0}   format: {1}",
    "ja": "チャネル: {0}   整形: {1}",
    "ko": "채널: {0}   포맷: {1}",
    "es": "canal: {0}   formato: {1}",
    "fr": "canal : {0}   format : {1}",
    "de": "Kanal: {0}   Format: {1}"
  },
  "配置文件:           {0} (0600) | {1} (0600)": {
    "en": "Config files:          {0} (0600) | {1} (0600)",
    "ja": "設定ファイル:          {0} (0600) | {1} (0600)",
    "ko": "설정 파일:             {0} (0600) | {1} (0600)",
    "es": "Archivos config:       {0} (0600) | {1} (0600)",
    "fr": "Fichiers config :      {0} (0600) | {1} (0600)",
    "de": "Konfigurationsdateien: {0} (0600) | {1} (0600)"
  },
  "配置文件已存在: {0}（如需重置为完整默认模板请加 --force 或用 `agx config reset`）": {
    "en": "Config file already exists: {0} (add `--force` to overwrite template or run `agx config reset`)",
    "ja": "設定ファイルは既に存在します: {0}（既定テンプレートで上書きする場合は `--force`、初期化は `agx config reset`）",
    "ko": "설정 파일이 이미 존재합니다: {0} (기본 템플릿으로 덮어쓰려면 `--force` 또는 `agx config reset` 사용)",
    "es": "El archivo de configuración ya existe: {0} (usa `--force` o `agx config reset`)",
    "fr": "Le fichier de configuration existe déjà : {0} (ajoutez `--force` ou lancez `agx config reset`)",
    "de": "Konfigurationsdatei existiert bereits: {0} (`--force` zum Überschreiben oder `agx config reset`)"
  },
  "配置键格式应为 `<section>.<key>`（可用分组: {0}），收到: {1}": {
    "en": "Config key must be `<section>.<key>` (sections: {0}); got: {1}",
    "ja": "設定キーは `<section>.<key>` 形式で指定してください（セクション: {0}）。入力値: {1}",
    "ko": "설정 키 형식은 `<section>.<key>`여야 합니다 (섹션: {0}), 입력값: {1}",
    "es": "La clave debe tener formato `<section>.<key>` (secciones: {0}); recibido: {1}",
    "fr": "La clé doit être au format `<section>.<key>` (sections : {0}) ; reçu : {1}",
    "de": "Schlüssel muss `<section>.<key>` lauten (Bereiche: {0}); erhalten: {1}"
  },
  "配置项 `{0}` 不能为负数。": {
    "en": "Config `{0}` cannot be negative.",
    "ja": "設定 `{0}` に負の値は指定できません。",
    "ko": "설정 `{0}`은(는) 음수일 수 없습니다.",
    "es": "La opción `{0}` no puede ser negativa.",
    "fr": "L'option `{0}` ne peut pas être négative.",
    "de": "Konfigurationswert `{0}` darf nicht negativ sein."
  },
  "配置项 `{0}` 端口范围必须为 1-65535，收到: {1}": {
    "en": "Config `{0}` port must be in 1-65535; got: {1}",
    "ja": "設定 `{0}` のポート範囲は 1〜65535 です（入力値: {1}）",
    "ko": "설정 `{0}` 포트 범위는 1-65535여야 합니다 (입력값: {1})",
    "es": "El puerto en `{0}` debe estar entre 1 y 65535; recibido: {1}",
    "fr": "Le port `{0}` doit être entre 1 et 65535 ; reçu : {1}",
    "de": "Port für `{0}` muss zwischen 1 und 65535 liegen; erhalten: {1}"
  },
  "配置项 `{0}` 需要 JSON 数组或逗号分隔整数。": {
    "en": "Config `{0}` requires a JSON array or comma-separated integers.",
    "ja": "設定 `{0}` には JSON 配列またはカンマ区切りの整数が必要です。",
    "ko": "설정 `{0}`에는 JSON 배열 또는 쉼표로 구분된 정수가 필요합니다.",
    "es": "La opción `{0}` requiere un array JSON o enteros separados por comas.",
    "fr": "L'option `{0}` attend un tableau JSON ou des entiers séparés par des virgules.",
    "de": "Konfiguration `{0}` erfordert ein JSON-Array oder kommagetrennte Ganzzahlen."
  },
  "配置项 `{0}` 需要整数，收到: {1}": {
    "en": "Config `{0}` requires an integer; got: {1}",
    "ja": "設定 `{0}` には整数が必要です（入力値: {1}）",
    "ko": "설정 `{0}`에는 정수가 필요합니다 (입력값: {1})",
    "es": "La opción `{0}` requiere un número entero; recibido: {1}",
    "fr": "L'option `{0}` attend un entier ; reçu : {1}",
    "de": "Konfiguration `{0}` erfordert eine Ganzzahl; erhalten: {1}"
  },
  "问题 {0}/{1}:": {
    "en": "Question {0}/{1}:",
    "ja": "設問 {0}/{1}:",
    "ko": "문항 {0}/{1}:",
    "es": "Pregunta {0}/{1}:",
    "fr": "Question {0}/{1} :",
    "de": "Frage {0}/{1}:"
  },
  "附带 {0} 个推荐方向，按 Ctrl+P 或输入 /pick 快速选择": {
    "en": "{0} suggested follow-ups attached; press Ctrl+P or type `/pick` to select",
    "ja": "{0} 件の推奨オプションがあります。Ctrl+P または `/pick` で選択できます",
    "ko": "추천 후속 방향 {0}개 포함됨; Ctrl+P 또는 `/pick`으로 빠르게 선택하세요",
    "es": "{0} sugerencias disponibles; pulsa Ctrl+P o escribe `/pick`",
    "fr": "{0} pistes suggérées ; appuyez sur Ctrl+P ou tapez `/pick`",
    "de": "{0} Folgeoptionen verfügbar; Ctrl+P drücken oder `/pick` eingeben"
  },
  "隐藏路径前缀: /{0}": {
    "en": "Secret path prefix: /{0}",
    "ja": "隠しパスプレフィックス: /{0}",
    "ko": "비밀 경로 접두사: /{0}",
    "es": "Prefijo de ruta oculta: /{0}",
    "fr": "Préfixe secret : /{0}",
    "de": "Geheimes Pfadpräfix: /{0}"
  },
  "题目数量不匹配：需要 {0} 个答案，实际收到 {1} 个。": {
    "en": "Question count mismatch: expected {0} answers, got {1}."
  },
  "首字 {0}s": {
    "en": "TTFT {0}s",
    "ja": "初動 {0}s",
    "ko": "첫토큰 {0}s",
    "es": "1er tok {0}s",
    "fr": "1er tok {0}s",
    "de": "TTFT {0}s"
  },
  "默认配置: 模型={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}": {
    "en": "Default config: model={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "ja": "既定設定: モデル={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "ko": "기본 설정: 모델={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "es": "Config por defecto: modelo={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "fr": "Config par défaut : modèle={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}",
    "de": "Standardkonfig: Modell={0} | input={1} | mode_id={2} | effort={3} | mode={4} | feature={5}"
  },
  "（与本地反向代理 {0} 共享入口）": {
    "en": " (sharing entrypoint with local reverse proxy {0})",
    "ja": "（ローカルリバースプロキシ {0} とエントリを共有）",
    "ko": " (로컬 리버스 프록시 {0}와 진입점 공유)",
    "es": " (compartiendo entrada con proxy inverso local {0})",
    "fr": " (partageant l'entrée avec le reverse-proxy local {0})",
    "de": " (gemeinsamer Einstieg mit lokalem Reverse-Proxy {0})"
  },
  "（共 {0} 个代码块，可用 /copy 1..{1} 单独复制代码）": {
    "en": " ({0} code blocks; use `/copy 1..{1}` to copy an individual block)",
    "ja": "（コードブロック計 {0} 個、`/copy 1..{1}` で個別コピー可）",
    "ko": " (총 {0}개 코드 블록, `/copy 1..{1}`로 개별 복사 가능)",
    "es": " ({0} bloques de código; usa `/copy 1..{1}` para copiar uno)",
    "fr": " ({0} blocs de code ; utilisez `/copy 1..{1}` pour en copier un)",
    "de": " ({0} Codeblöcke; `/copy 1..{1}` zum einzelnen Kopieren)"
  },
  "（可用 /copy 1..{0} 单独复制代码块）": {
    "en": " (use `/copy 1..{0}` to copy an individual code block)",
    "ja": "（`/copy 1..{0}` で個別コードブロックをコピー可）",
    "ko": " (`/copy 1..{0}`으로 개별 코드 블록 복사 가능)",
    "es": " (usa `/copy 1..{0}` para copiar un bloque individual)",
    "fr": " (utilisez `/copy 1..{0}` pour copier un bloc précis)",
    "de": " (`/copy 1..{0}` für einzelnen Codeblock nutzen)"
  },
  "；当前账号实时模型: {0}": {
    "en": "; account live models: {0}",
    "ja": "；アカウントの実モデル: {0}",
    "ko": "; 현재 계정 실시간 모델: {0}",
    "es": "; modelos en vivo de la cuenta: {0}",
    "fr": " ; modèles disponibles du compte : {0}",
    "de": "; Live-Modelle des Kontos: {0}"
  },
  "缺少 {0}": {
    "en": "missing {0}",
    "ja": "不足: {0}",
    "ko": "누락: {0}",
    "es": "falta {0}",
    "fr": "manquant : {0}",
    "de": "fehlt: {0}"
  },
  "缺失: {0}": {
    "en": "missing: {0}",
    "ja": "不足: {0}",
    "ko": "누락: {0}",
    "es": "falta: {0}",
    "fr": "manquant : {0}",
    "de": "fehlt: {0}"
  },
  "可用 ({0})": {
    "en": "available ({0})",
    "ja": "利用可能 ({0})",
    "ko": "사용 가능 ({0})",
    "es": "disponible ({0})",
    "fr": "disponible ({0})",
    "de": "verfügbar ({0})"
  },
  "可用 (SAPISIDHASH 来源: {0})": {
    "en": "available (SAPISIDHASH source: {0})",
    "ja": "利用可能 (SAPISIDHASH 取得元: {0})",
    "ko": "사용 가능 (SAPISIDHASH 출처: {0})",
    "es": "disponible (origen SAPISIDHASH: {0})",
    "fr": "disponible (source SAPISIDHASH : {0})",
    "de": "verfügbar (SAPISIDHASH-Quelle: {0})"
  },
  "未在 PATH 中检测到 `agy` CLI；插件包已生成至 {0}": {
    "en": "`agy` CLI not detected in PATH; plugin bundle generated at {0}",
    "ja": "PATH 内に `agy` CLI が未検出のため、プラグイン一式を {0} に出力しました",
    "ko": "PATH에서 `agy` CLI가 감지되지 않아 플러그인 번들을 {0}에 생성했습니다",
    "es": "No se detectó `agy` en PATH; paquete del plugin generado en {0}",
    "fr": "CLI `agy` absent du PATH ; paquet d'extension généré sous {0}",
    "de": "`agy` nicht im PATH erkannt; Plugin-Paket erzeugt unter {0}"
  },
  "后台 Worker 进程已非正常退出。 诊断日志: {0}": {
    "en": "Background worker process exited unexpectedly. Diagnostic log: {0}",
    "ja": "バックグラウンド Worker が異常終了しました。診断ログ: {0}",
    "ko": "백그라운드 Worker 프로세스가 비정상 종료되었습니다. 진단 로그: {0}",
    "es": "El proceso worker terminó inesperadamente. Registro de diagnóstico: {0}",
    "fr": "Le worker d'arrière-plan s'est arrêté anormalement. Journal : {0}",
    "de": "Hintergrund-Worker unerwartet beendet. Diagnoselog: {0}"
  },
  "Shell 环境变量 (source {0} 后可直接零参数使用 google-genai SDK):": {
    "en": "Shell environment variables (`source {0}` to use google-genai SDK with zero arguments):",
    "ja": "シェル環境変数 (`source {0}` で google-genai SDK を引数なしで利用可能):",
    "ko": "셸 환경 변수 (`source {0}` 실행 후 무인자로 google-genai SDK 사용 가능):",
    "es": "Variables de entorno de shell (`source {0}` para usar google-genai SDK sin argumentos):",
    "fr": "Variables d'environnement shell (`source {0}` pour utiliser le SDK google-genai sans arguments) :",
    "de": "Shell-Umgebungsvariablen (`source {0}` für parameterlose Nutzung des google-genai SDK):"
  },
  "模型={0}": {
    "en": "model={0}",
    "ja": "モデル={0}",
    "ko": "모델={0}",
    "es": "modelo={0}",
    "fr": "modèle={0}",
    "de": "Modell={0}"
  },
  "生效配置: 模型={0}": {
    "en": "Effective config: model={0}",
    "ja": "有効な設定: モデル={0}",
    "ko": "적용된 설정: 모델={0}",
    "es": "Config activa: modelo={0}",
    "fr": "Config active : modèle={0}",
    "de": "Aktive Konfig: Modell={0}"
  },
  "通道={0}": {
    "en": "transport={0}",
    "ja": "チャネル={0}",
    "ko": "채널={0}",
    "es": "canal={0}",
    "fr": "canal={0}",
    "de": "Kanal={0}"
  },
  "只读={0}": {
    "en": "readonly={0}",
    "ja": "読取専用={0}",
    "ko": "읽기전용={0}",
    "es": "solo-lectura={0}",
    "fr": "lecture-seule={0}",
    "de": "Readonly={0}"
  },
  "空闲熔断={0}m": {
    "en": "idle-cutoff={0}m",
    "ja": "自動停止={0}m",
    "ko": "유휴차단={0}m",
    "es": "corte={0}m",
    "fr": "arrêt={0}m",
    "de": "Idle={0}m"
  },
  "来源={0}": {
    "en": "source={0}",
    "ja": "決定元={0}",
    "ko": "출처={0}",
    "es": "origen={0}",
    "fr": "source={0}",
    "de": "Quelle={0}"
  },
  "配置项 ui.lang={0}": {
    "en": "config ui.lang={0}",
    "ja": "設定 ui.lang={0}",
    "ko": "설정 ui.lang={0}",
    "es": "config ui.lang={0}",
    "fr": "config ui.lang={0}",
    "de": "Konfig ui.lang={0}"
  },
  "界面语言已切换为 {0} ({1})": {
    "en": "UI language switched to {0} ({1})",
    "ja": "表示言語を {0} ({1}) に切り替えました",
    "ko": "인터페이스 언어가 {0} ({1})(으)로 전환되었습니다",
    "es": "Idioma de interfaz cambiado a {0} ({1})",
    "fr": "Langue de l'interface changée en {0} ({1})",
    "de": "Oberflächensprache gewechselt zu {0} ({1})"
  },
  "{0} 界面语言已切换为 {1} ({2})": {
    "en": "{0} UI language switched to {1} ({2})",
    "ja": "{0} 表示言語を {1} ({2}) に切り替えました",
    "ko": "{0} 인터페이스 언어가 {1} ({2})(으)로 전환되었습니다",
    "es": "{0} Idioma de interfaz cambiado a {1} ({2})",
    "fr": "{0} Langue de l'interface changée en {1} ({2})",
    "de": "{0} Oberflächensprache gewechselt zu {1} ({2})"
  },
  "界面语言已切换 -> {0} ({1})": {
    "en": "UI language switched -> {0} ({1})",
    "ja": "表示言語を切替 -> {0} ({1})",
    "ko": "인터페이스 언어 전환됨 -> {0} ({1})",
    "es": "Idioma cambiado -> {0} ({1})",
    "fr": "Langue changée -> {0} ({1})",
    "de": "Sprache gewechselt -> {0} ({1})"
  },
  "界面语言 -> {0} ({1})": {
    "en": "UI language -> {0} ({1})",
    "ja": "表示言語 -> {0} ({1})",
    "ko": "인터페이스 언어 -> {0} ({1})",
    "es": "Idioma -> {0} ({1})",
    "fr": "Langue -> {0} ({1})",
    "de": "Sprache -> {0} ({1})"
  },
  "界面语言 -> {0}": {
    "en": "UI language -> {0}",
    "ja": "表示言語 -> {0}",
    "ko": "인터페이스 언어 -> {0}",
    "es": "Idioma -> {0}",
    "fr": "Langue -> {0}",
    "de": "Sprache -> {0}"
  },
  "已切换界面语言 -> {0} ({1})": {
    "en": "Switched UI language -> {0} ({1})",
    "ja": "表示言語を切替 -> {0} ({1})",
    "ko": "인터페이스 언어 전환됨 -> {0} ({1})",
    "es": "Idioma cambiado -> {0} ({1})",
    "fr": "Langue changée -> {0} ({1})",
    "de": "Sprache gewechselt -> {0} ({1})"
  },
  "当前界面语言: {0} ({1})": {
    "en": "Current UI language: {0} ({1})",
    "ja": "現在の UI 言語: {0} ({1})",
    "ko": "현재 UI 언어: {0} ({1})",
    "es": "Idioma actual de interfaz: {0} ({1})",
    "fr": "Langue actuelle de l'interface : {0} ({1})",
    "de": "Aktuelle UI-Sprache: {0} ({1})"
  },
  "当前界面语言: {0} ({1}) | 来源={2}": {
    "en": "Current UI language: {0} ({1}) | source={2}",
    "ja": "現在の表示言語: {0} ({1}) | 決定元={2}",
    "ko": "현재 인터페이스 언어: {0} ({1}) | 출처={2}",
    "es": "Idioma actual: {0} ({1}) | origen={2}",
    "fr": "Langue actuelle : {0} ({1}) | source={2}",
    "de": "Aktuelle Sprache: {0} ({1}) | Quelle={2}"
  },
  "可选语言: {0}": {
    "en": "Available languages: {0}",
    "ja": "選択可能な言語: {0}",
    "ko": "선택 가능한 언어: {0}",
    "es": "Idiomas disponibles: {0}",
    "fr": "Langues disponibles : {0}",
    "de": "Verfügbare Sprachen: {0}"
  },
  "{0}        查看或切换界面语言（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）": {
    "en": "{0}        View or switch UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "{0}        表示言語を確認・切替（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）",
    "ko": "{0}        인터페이스 언어 확인/전환 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "{0}        Ver o cambiar idioma de interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "{0}        Voir ou changer la langue (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "{0}        Oberflächensprache anzeigen/wechseln (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "{0}      查看或切换界面语言（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）": {
    "en": "{0}      View or switch UI language (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "ja": "{0}      表示言語を確認・切替（auto / en / zh-CN / zh-TW / ja / ko / es / fr / de）",
    "ko": "{0}      인터페이스 언어 확인/전환 (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "es": "{0}      Ver o cambiar idioma de interfaz (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "fr": "{0}      Voir ou changer la langue (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)",
    "de": "{0}      Oberflächensprache anzeigen/wechseln (auto / en / zh-CN / zh-TW / ja / ko / es / fr / de)"
  },
  "{0}        查看或切换界面语言（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）": {
    "en": "{0}        View or switch UI language (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "ja": "{0}        表示言語を確認・切替（auto/en/zh-CN/zh-TW/ja/ko/es/fr/de）",
    "ko": "{0}        인터페이스 언어 확인/전환 (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "es": "{0}        Ver o cambiar idioma de interfaz (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "fr": "{0}        Voir ou changer la langue (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)",
    "de": "{0}        Oberflächensprache anzeigen/wechseln (auto/en/zh-CN/zh-TW/ja/ko/es/fr/de)"
  },
  "{0} — Subagent 省配额转发": {
    "en": "{0} — Quota-saving Subagent relay",
    "ja": "{0} — Subagent 省クォータ転送",
    "ko": "{0} — Subagent 쿼터 절약 전달",
    "es": "{0} — Reenvío Subagent ahorrador de cuota",
    "fr": "{0} — Relais Subagent économe en quota",
    "de": "{0} — Kontingentsparendes Subagent-Relay"
  },
  "{0} 已接续会话: __AGX_CONV_REF__ ({1} 轮历史)": {
    "en": "{0} Resumed conversation: __AGX_CONV_REF__ ({1} history turns)",
    "ja": "{0} 会話を再開しました: __AGX_CONV_REF__ (履歴 {1} ターン)",
    "ko": "{0} 대화 이어하기 완료: __AGX_CONV_REF__ (기록 {1}턴)",
    "es": "{0} Conversación reanudada: __AGX_CONV_REF__ ({1} turnos)",
    "fr": "{0} Conversation reprise : __AGX_CONV_REF__ ({1} tours)",
    "de": "{0} Sitzung fortgesetzt: __AGX_CONV_REF__ ({1} Runden)"
  },
  "已接续会话: __AGX_CONV_REF__ ({0} 轮历史)": {
    "en": "Resumed conversation: __AGX_CONV_REF__ ({0} history turns)",
    "ja": "会話を再開しました: __AGX_CONV_REF__ (履歴 {0} ターン)",
    "ko": "대화 이어하기 완료: __AGX_CONV_REF__ (기록 {0}턴)",
    "es": "Conversación reanudada: __AGX_CONV_REF__ ({0} turnos)",
    "fr": "Conversation reprise : __AGX_CONV_REF__ ({0} tours)",
    "de": "Sitzung fortgesetzt: __AGX_CONV_REF__ ({0} Runden)"
  },
  "已切换界面语言为 {0} ({1})": {
    "en": "Switched UI language to {0} ({1})",
    "ja": "UI 言語を {0} ({1}) に切り替えました",
    "ko": "UI 언어를 {0} ({1})(으)로 전환했습니다",
    "es": "Idioma de interfaz cambiado a {0} ({1})",
    "fr": "Langue de l'interface changée en {0} ({1})",
    "de": "UI-Sprache gewechselt zu {0} ({1})"
  },
  "已切换至 {0}（轻量 Haiku Subagent 转发已开启）。": {
    "en": "Switched to {0} (lightweight Haiku Subagent relay active).",
    "ja": "{0} に切り替えました（軽量 Haiku Subagent 転送オン）。",
    "ko": "{0}(으)로 전환됨 (경량 Haiku Subagent 전달 활성화).",
    "es": "Cambiado a {0} (reenvío ligero Subagent Haiku activo).",
    "fr": "Basculé sur {0} (relais léger Subagent Haiku actif).",
    "de": "Auf {0} gewechselt (leichtgewichtiges Haiku-Subagent-Relay aktiv)."
  },
  "已切换至 {0}（轻量 flash_lite Subagent 转发已开启，远端会话上下文自动保持）。": {
    "en": "Switched to {0} (lightweight flash_lite Subagent relay active; remote conversation context is preserved automatically).",
    "ja": "{0} に切り替えました（軽量 flash_lite Subagent 転送オン・リモート会話コンテキストは自動維持されます）。",
    "ko": "{0}(으)로 전환됨 (경량 flash_lite Subagent 전달 활성화, 원격 대화 컨텍스트 자동 유지).",
    "es": "Cambiado a {0} (reenvío Subagent flash_lite activo; el contexto remoto se conserva automáticamente).",
    "fr": "Basculé sur {0} (relais Subagent flash_lite actif ; contexte distant conservé automatiquement).",
    "de": "Auf {0} gewechselt (flash_lite-Subagent-Relay aktiv; entfernter Sitzungskontext bleibt erhalten)."
  },
  "峰值 {0}": {
    "en": "Peak {0}",
    "ja": "ピーク {0}",
    "ko": "피크 {0}",
    "es": "Pico {0}",
    "fr": "Pic {0}",
    "de": "Spitze {0}"
  },
  "搜索: {0}": {
    "en": "Search: {0}",
    "ja": "検索: {0}",
    "ko": "검색: {0}",
    "es": "Buscar: {0}",
    "fr": "Rechercher : {0}",
    "de": "Suche: {0}"
  }
}

_GLOSSARY_PREFIXES: dict[str, tuple[tuple[str, str], ...]] = {
    "ja": (("Error: ", "エラー: "), ("Warning: ", "警告: "), ("Tip: ", "ヒント: "), ("Note: ", "注記: "), ("Usage: ", "使用法: "), ("Failed: ", "失敗: "), ("Status: ", "状態: ")),
    "ko": (("Error: ", "오류: "), ("Warning: ", "경고: "), ("Tip: ", "팁: "), ("Note: ", "참고: "), ("Usage: ", "사용법: "), ("Failed: ", "실패: "), ("Status: ", "상태: ")),
    "es": (("Error: ", "Error: "), ("Warning: ", "Advertencia: "), ("Tip: ", "Consejo: "), ("Note: ", "Nota: "), ("Usage: ", "Uso: "), ("Failed: ", "Fallo: "), ("Status: ", "Estado: ")),
    "fr": (("Error: ", "Erreur : "), ("Warning: ", "Avertissement : "), ("Tip: ", "Astuce : "), ("Note: ", "Note : "), ("Usage: ", "Utilisation : "), ("Failed: ", "Échec : "), ("Status: ", "État : ")),
    "de": (("Error: ", "Fehler: "), ("Warning: ", "Warnung: "), ("Tip: ", "Tipp: "), ("Note: ", "Hinweis: "), ("Usage: ", "Verwendung: "), ("Failed: ", "Fehlgeschlagen: "), ("Status: ", "Status: ")),
}

def to_traditional_chinese(text: str) -> str:
    """Convert Simplified Chinese UI strings into idiomatic Traditional Chinese (`zh-TW`)."""
    if not text:
        return text
    out = text
    for src_term, dst_term in _ZHTW_TERMS:
        if src_term in out:
            out = out.replace(src_term, dst_term)
    return out.translate(_S2T_TRANS)

def translate_via_glossary(src_zh: str, lang: str, en_text: str | None) -> str | None:
    """Localize leading UI prefixes for `ja`/`ko`/`es`/`fr`/`de` when a rare diagnostic only defines `en`."""
    if not en_text:
        return None
    out = en_text
    for en_pref, loc_pref in _GLOSSARY_PREFIXES.get(lang, ()):
        if out.startswith(en_pref):
            return loc_pref + out[len(en_pref):]
    return out

def translate_structured_ui_line(core_zh: str, lang: str, depth: int = 1) -> str | None:
    """Translate composite ` | ` or ` · ` status lines ONLY when individual segments match anchored UI catalog entries."""
    if depth > 2 or not core_zh or len(core_zh) > 600:
        return None
    import i18n as _i18n
    for sep in (" | ", " · "):
        if sep in core_zh:
            parts = core_zh.split(sep)
            if len(parts) <= 12:
                t_parts = [_i18n._translate_single_segment(p, lang, {}, depth + 1) for p in parts]
                if any(tp != op for tp, op in zip(t_parts, parts)):
                    return sep.join(t_parts)
    m_kv = re.match(r"^([^:=：]{1,24})([:：=]\s*)(.+)$", core_zh)
    if m_kv:
        k_raw, sep_kv, v_raw = m_kv.group(1).strip(), m_kv.group(2), m_kv.group(3)
        if k_raw in EXACT_CATALOG or (k_raw + ":") in EXACT_CATALOG:
            tk = _i18n._translate_single_segment(k_raw, lang, {}, depth + 1)
            tv = _i18n._translate_single_segment(v_raw, lang, {}, depth + 1)
            norm_sep = ": " if sep_kv.startswith("：") and lang != "zh-TW" else sep_kv
            if tk != k_raw or tv != v_raw:
                return f"{tk}{norm_sep}{tv}"
    return None
