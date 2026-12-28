clear
%sauvegarde
FID = fopen('./Points.txt','wt');
%defs des consts
D = 0.042; 
alpha = 6;
npoint = 20;

%init rand
rand('twister',sum(100*clock))

random1 = rand(1,npoint);
random2 = rand(1,npoint);
random3 = rand(1,npoint);

for i=1:npoint
    
   n = round(random2(i));
   
   X(i) = 0.015*i;   
   X(i) = X(i)+(-1)^n*X(i)*D*random3(i);
   Y(i) = 1 + alpha*X(i);
   Y(i) = Y(i)+(-1)^n*Y(i)*D*random1(i);
end

F = fittype('1+a*x+b*x^2');
[FITTEDMODEL,GOODNESS,OUTPUT] = FIT(X',Y',F)

Fit = fit(X',Y',F); 

coef = coeffvalues(Fit);
a=coef(1);
b=coef(2);

fit = 1+a.*X+b.*X.*X;


save =[X;Y];  

fprintf(FID,'%.6f %.6f\n',save);

%hold on
%errorbar(X,Y,D*Y,'+')
plot(X,Y,'+',X,fit)
%hold off
fclose(FID);